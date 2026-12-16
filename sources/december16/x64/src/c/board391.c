#include "board391.h"
/* XP x64 board groups use 64-bit object pointers and 24-byte request
   descriptors. All offsets in the shared surface are firmware byte offsets. */
enum { VFE=0, VF=1, POLICY=2, RAIL=3 };
struct Job {
    U refs,done,status,lease;
    B *g,*p,*group,*output,*surface;
    U kind,get;
    U mask[8];
    B header[4],rpc[16],cmd[28],ack[48];
    Transfer391 data;
};
static void drop(struct Job*t){
    if(!__sync_sub_and_fetch(&t->refs,1))free_pool391(t);
}
static void release(struct Job*t){
    if(__sync_bool_compare_and_swap(&t->lease,1,0))pmu_release391(t->g,t->p);
}
static int bit(struct Job*t,U i){return !!(t->mask[i/32]&(1u<<(i%32)));}
static U decode(struct Job*t,U format){
    B*group=t->group,*src=t->surface,*out=t->output;
    if(!group||!P(group,8)||!src||!out)return 0x1f;
    int vf=format==VF,volt=format>=POLICY;
    U limit=vf?255:32,header=vf?48:16,stride=volt?48:vf?16:32;
    if(D(t->header,0)!=D(src,0))return 0x56;
    for(U i=0;i<(vf?8:1);i++)if(D(src,4+4*i)!=t->mask[i])return 0x56;
    /* Validate the full selection before changing even one XP row. */
    for(U i=0;i<limit;i++)if(bit(t,i)){
        B*o=object391(group,i);
        if(!o)return 0x56;
        U tag=src[header+stride*i];
        if(volt){
            if(*o!=1||tag!=1)return 0x56;
        }else if(vf){
            if(*o>1||tag!=*o+1)return 0x56;
        }else if(tag!=*o||(tag!=2&&tag!=3&&tag!=7&&tag!=8&&tag!=9))return 0x56;
    }
    for(U i=0;i<limit;i++)if(bit(t,i)){
        B*z=out+header+(volt?48:16)*i;
        B*r=src+header+stride*i;
        if(vf){
            B*o=object391(group,i);
            *z=*o;
            copy391(z+4,r+4,8);
            /* Native XP64 4d80a2 writes this cached value from byte 12.
               The newer firmware row has a different field there. */
            if(*o)W(z,12)=W(o,0x66);
        }else copy391(z,r,volt?(format==RAIL?36:48):16);
    }
    return 0;
}
static void complete(B*g,B*msg,B*ctx,U seq,U rc){
    struct Job*t=(struct Job*)ctx;
    U unit=t->rpc[0];
    if(!rc){
        if((unit!=19&&unit!=13&&unit!=14)||t->rpc[12]!=t->kind||t->rpc[13]!=t->get)rc=0x56;
        else rc=result391(msg,t->rpc,unit,0,0);
    }
    if(!rc&&t->get)rc=decode(t,unit==14?(t->kind==0?RAIL:POLICY):unit==13?VF:VFE);
    release(t);
    t->status=rc;
    __atomic_store_n(&t->done,1,__ATOMIC_RELEASE);
    drop(t);
}
static U abort_job(struct Job*t,U rc){
    release(t);drop(t);drop(t);
    return rc;
}
static U dispatch(struct Job*t,U unit){
    B*g=t->g,*p=t->p;
    __sync_synchronize();
    t->rpc[0]=unit;t->rpc[3]=255;t->rpc[12]=t->kind;t->rpc[13]=t->get;
    envelope391(t->cmd,t->ack,&t->data,t->rpc,16,unit==19?3:unit);
    U h=0;
    A timer[8]={0};
    ((Begin391)P(g,0x2b8))(g,0,(B*)timer,0);
    U rc=native_sync(p)(g,p,t->cmd,t->ack,&t->data,1,complete,(B*)t,&h,(B*)timer);
    U done=__atomic_load_n(&t->done,__ATOMIC_ACQUIRE);
    if(rc&&!done)return abort_job(t,rc);
    if(!rc)rc=done?t->status:0x56;
    drop(t);
    return rc;
}
static struct Job*make(B*g,B*p,B*group,U kind){
    struct Job*t=(struct Job*)new_pool391(0,sizeof(*t),0x37424656);
    if(!t)return 0;
    zero391(t,sizeof(*t));
    t->refs=2;t->g=g;t->p=p;t->group=group;t->kind=kind;t->status=0x56;
    return t;
}
static U map(struct Job*t,U offset){
    B*cpu=0;
    U rc=pmu_acquire391(t->g,t->p,&cpu);
    if(!rc){t->lease=1;t->surface=cpu+offset;}
    return rc;
}
static U get(B*g,B*h,B*r){
    if(r!=h+0x40||!P(r,8)||!P(h,8))return 0x1f;
    U vf=h[32]==28&&h[33]==4,vfe=h[32]==19&&h[33]==0;
    U rail=h[32]==14&&h[33]==0,volt=h[32]==14&&(rail||h[33]==2);
    if(!vf&&!vfe&&!volt)return 0x1f;
    B*owner=P(g,volt?0x1eb8:vf?0x1e70:0x1e80);
    if(!owner||h!=owner+(volt?volt_group(h[33]):vf?0x3790:0x6180))return 0x56;
    if(r[0]!=((vf||volt)?2:4)||r[2]!=(vf?48:16)||r[3]!=(volt?48:16)||
       D(r,4)!=(volt?0x610:vf?0x1020:0x210))return 0x1f;
    B*s=P(r,8),*p=P(g,0x1ef0);
    if(!p||s[0]!=(vf?2:1)||s[1]||s[3]||(!vf&&s[2]>32)||(vf&&(D(s,32)&0x80000000u)))return 0x1f;
    for(U i=0;i<(vf?255:32);i++)if(active391(s,i)&&(i>=s[2]||!object391(h,i)))return 0x1f;
    struct Job*t=make(g,p,h,h[33]);
    if(!t)return 0x51;
    t->output=s;t->get=1;
    D(t->header,0)=D(s,0);
    for(U i=0;i<(vf?8:1);i++)t->mask[i]=D(s,4+4*i);
    U rc=map(t,volt?(rail?0x59108:0x58af8):vf?0x12c78:0x50868);
    if(rc)return abort_job(t,rc);
    zero391(t->surface,volt?0x610:vf?0x1020:0x410);
    copy391(t->surface,s,vf?48:16);
    return dispatch(t,volt?14:vf?13:19);
}
U board391(B*g,B*h,B*r){
    if(!g||!h||!r)return 0x1f;
    if(r!=h+0x28)return get(g,h,r);
    U unit=h[32],k=h[33],n,offset;
    if(unit==14&&k<=2){
        n=k==1?0x610:0x410;
        offset=k==2?0x582d8:k==1?0x57cc8:0x586e8;
    }else if(unit==28&&k<=5){
        static const H lengths[]={0x830,0x4fe0,0x210,0x420,0x1020,0x610};
        static const H tables[]={0x79c8,0x9038,0x75b8,0x8c18,0xf008,0x8408};
        n=lengths[k];offset=tables[k];
    }else if(unit==19&&k==2){
        n=0xcf60;offset=0x1b308;k=6;
    }else if(unit==19&&k<=1){
        n=k?0x2010:0xc10;offset=k?0x174a8:0x194b8;
    }else return 0x1f;
    B*src=P(r,8);
    if(D(r,4)!=n||!src)return 0x1f;
    B*p=P(g,0x1ef0);
    if(!p)return 0x40;
    struct Job*t=make(g,p,h,k);
    if(!t)return 0x51;
    U rc=map(t,offset);
    if(!rc){
        if(unit==14)rc=volt_table391(g,h,src,t->surface);
        else if(unit==28)rc=clock_table391(g,h,src,t->surface);
        else if(k==6)rc=states391(g,h,src,t->surface);
        else rc=vfe_table391(g,h,src,t->surface);
    }
    if(rc)return abort_job(t,rc);
    return dispatch(t,unit==28?13:unit);
}
