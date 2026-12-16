#include "fw391.h"
/* One slot per PMU instance. Firmware receives the GPU mapping. Host code
 * uses only the separately held CPU mapping, never the wire pointer. */
#define LENGTH 0x59718u
struct Surface {
    volatile A owner;
    volatile U busy;
    U mapped;
    B*gpu,*pmu,*obj,*cpu;
};
_Static_assert(sizeof(struct Surface)==48,"private PMU slot");
extern struct Surface *pmu_slots(void);
extern U xp_buffer(B*,B*,B**);
extern U xp_describe(B*);
extern U xp_bind(B*);
extern B*xp_map(B*,B*,B*);
extern void xp_unmap(B*,B*,B*,B**,U);
extern U xp_unbind(B*);
extern U xp_free_description(B*);
extern U xp_destroy_buffer(B**);
extern void *xp_fill(void*,int,A);
extern U xp_rail_property(B*,B*);
typedef U (*Write)(B*,B*,U,B*,U,B);
static struct Surface*lookup(B*p){
    struct Surface *t=pmu_slots();
    for(U i=0;i<16;i++)if(t[i].owner==(A)p)return &t[i];
    return 0;
}
static U enter(struct Surface*s,B*g,B*p){
    if(!__sync_bool_compare_and_swap(&s->busy,0,1))return 0x63;
    if(s->owner!=(A)p||s->gpu!=g||s->pmu!=p){
        __atomic_store_n(&s->busy,0,__ATOMIC_RELEASE);return 0x1f;
    }
    return 0;
}
static void finish(struct Surface*s,int empty){
    if(empty){s->gpu=0;s->pmu=0;__atomic_store_n(&s->owner,0,__ATOMIC_RELEASE);}
    else __atomic_store_n(&s->busy,0,__ATOMIC_RELEASE);
}
static U release(struct Surface*s){
    U r;
    if(s->cpu){
        xp_unmap(s->gpu,P(s->gpu,0x1e48),P(s->obj,16),&s->cpu,1);
        s->cpu=0;
    }
    if(s->mapped){
        if((r=xp_unbind(s->obj)))return r;
        s->mapped=0;
    }
    if(s->obj){
        if((r=xp_free_description(s->obj)))return r;
        if((r=xp_destroy_buffer(&s->obj)))return r;
    }
    return 0;
}
static U prepare(struct Surface*s){
    U r=xp_buffer(s->gpu,s->pmu,&s->obj);
    B*o=s->obj;
    if(r)return r;
    if(!o)return 0x40;
    Q(o,8)=LENGTH; D(o,0x18)=2; D(o,0x1c)=1;
    if((r=xp_describe(o)))return r;
    if((r=xp_bind(o))){
        s->mapped=Q(o,40)!=0;
        return r;
    }
    s->mapped=1;
    s->cpu=xp_map(s->gpu,P(s->gpu,0x1e48),P(o,16));
    if(!s->cpu)return 0x40;
    xp_fill(s->cpu,0,LENGTH);
    return 0;
}
static U wire(struct Surface*s,B*dst){
    B*o=s->obj;
    if(!o||!s->mapped||!s->cpu)return 0x1f;
    if(Q(o,8)>0xffffff)return 0xffff;
    Q(dst,0)=Q(o,40);D(dst,8)=D(o,8)|((U)o[48]<<24);
    return 0;
}
static U ensure(B*g,B*p,B*dst){
    struct Surface*s=lookup(p);
    U r;
    if(s){
        if((r=enter(s,g,p)))return r;
        r=wire(s,dst);
        finish(s,0);return r;
    }
    struct Surface*t=pmu_slots();
    for(U i=0;i<16;i++){
        s=&t[i];
        if(!__sync_bool_compare_and_swap(&s->owner,0,1))continue;
        s->busy=1;s->gpu=g;s->pmu=p;
        __atomic_store_n(&s->owner,(A)p,__ATOMIC_RELEASE);
        r=prepare(s);
        if(r)release(s); else r=wire(s,dst);
        finish(s,!s->obj&&!s->cpu&&!s->mapped);
        return r;
    }
    return 0x51;
}
U pmu_argv391(B*g,B*p,U off,B*src,U n,B port){
    Write write=(Write)P(p,0x6d0);
    if(n!=48||port||src!=p+0x978||off<12||!late(g))
        return write(g,p,off,src,n,port);
    B cmd[60]={0};
    for(U i=0;i<48;i++)cmd[i]=src[i];
    U r=xp_rail_property(g,cmd+56);
    if(r && r!=0x56)return r;
    D(cmd,56)=!r&&cmd[56]?4:0;
    if((r=ensure(g,p,cmd+44)))return r;
    return write(g,p,off-12,cmd,60,port);
}
U pmu_cleanup391(B*g,B*p,U rc){
    if(rc||!g||!p)return rc;
    struct Surface*s=lookup(p);
    if(!s)return 0;
    U r=enter(s,g,p);
    if(r)return r;
    r=release(s);
    finish(s,!r);
    return r;
}
U pmu_acquire391(B*g,B*p,B**cpu){
    if(!p||!cpu)return 0x1f;
    struct Surface*s=lookup(p);
    if(!s)return 0x1f;
    U r=enter(s,g,p);
    if(r)return r;
    if(!s->cpu||!s->mapped){finish(s,0);return 0x1f;}
    *cpu=s->cpu;return 0;
}
void pmu_release391(B*g,B*p){
    if(!p)return;
    struct Surface*s=lookup(p);
    if(s&&s->gpu==g&&s->pmu==p)finish(s,0);
}
/* Only the first GPU load site calls this wrapper. A live PMU still owns
 * the GPU mapping until its own native detach returns success and state 0.
 * Always return the original load result, including when cleanup fails. */
extern U xp_first_load(B*,U);
extern U xp_detach_pmu(B*,B*,B);
U pmu_first_load391(B*g,U flags){
    U rc=xp_first_load(g,flags);
    if(!rc || flags || !g || D(g,0xcb0)!=0x130 ||
       (D(g,0xcac)!=7 && D(g,0xcac)!=8) || g[0x946] || !late(g))return rc;
    B*p=P(g,0x1ef0);
    struct Surface*s=p?lookup(p):0;
    if(!s || s->gpu!=g || s->pmu!=p || !s->obj || !s->mapped ||
       P(p,0x3b8)!=(B*)xp_detach_pmu || D(p,0xa70)!=3)return rc;
    if(!xp_detach_pmu(g,p,1) && !D(p,0xa70))pmu_cleanup391(g,p,0);
    return rc;
}
