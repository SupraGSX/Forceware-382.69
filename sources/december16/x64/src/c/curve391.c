#include "board391.h"
/* A queued request retains both its wire representation and, for group 1,
   the surface lease. The native synchronous path already includes a wait. */
typedef struct {
    U refs,done,status,lease;
    B*g,*p;
    Done391 callback;
    B*arg;
    Transfer391 data;
    B request[324],cmd[28],reply[48];
} Curve;
static void drop(Curve*t){
    if(!__sync_sub_and_fetch(&t->refs,1))free_pool391(t);
}
static void release(Curve*t){
    if(__sync_bool_compare_and_swap(&t->lease,1,0))pmu_release391(t->g,t->p);
}
static U convert(B*d,const B*s){
    U mask=D(s,4),extent=s[2];
    if(s[0]!=1||s[1]||s[3]||extent>32||s[8]>16||!mask||(extent<32&&(mask>>extent)))return 0x1f;
    for(U i=0;i<32;i++)if((mask&(1u<<i))&&D(s,16+i*208)!=3)return 0x56;
    zero391(d,0x6210);copy391(d,s,16);
    for(U i=0;i<32;i++)if(mask&(1u<<i)){
        const B*r=s+16+i*208;
        B*z=d+16+i*784;
        copy391(z,r,8);
        copy391(z+12,r+8,s[8]*12);
    }
    return 0;
}
static U runtime(B*g,B*z,const B*s){
    B*v=P(g,0x1eb8),*clk=P(g,0x1e70);
    if(!v||!clk)return 0x1f;
    U mask=D(v,0x5a0),n=clk[0x29d8];
    if(!mask||!n||n>16)return 0x1f;
    z[0]=s[0];
    for(U i=0;i<32;i++)if(mask&(1u<<i))D(z,4+4*i)=D(s,4+4*i);
    for(U i=0;i<n;i++){
        const B*r=s+0x104+12*i;
        if(!D(r,0))return 0x1f;
        copy391(z+0x84+12*i,r,9);
    }
    return 0;
}
static void complete(B*g,B*m,B*ctx,U seq,U rc){
    Curve*t=(Curve*)ctx;
    B*z=t->request;
    if(t->arg){
        if(!rc)rc=z[12]!=7||z[13]?0x56:result391(m,z,19,0,0);
        B legacy[8]={19,8};
        /* 11-9 curve ACK is issued only for a validated, successful
           response on one of the two supported late dies. */
        if(!rc&&g&&D(g,0xcb0)==0x130&&(D(g,0xcac)==7||D(g,0xcac)==8))legacy[5]=1;
        t->callback(g,legacy,t->arg,seq,rc);
        release(t);
    }else{
        if(!rc&&(!m||m[0]!=19||m[1]<6||m[4]||m[5]!=1))rc=0x56;
        t->callback(g,m,0,seq,rc);
    }
    t->status=rc;
    __atomic_store_n(&t->done,1,__ATOMIC_RELEASE);
    drop(t);
}
static U post(Submit391 fn,int sync,COMMAND_ARGS){
    if(!late(g)||!c||(c[7]!=1&&(c[7]||!d||d->in.len!=452)))return fn(FORWARD_ARGS);
    U group=c[7];
    if(!fn||!d||!seq||!timer||r||q!=1||!cb||(A)arg!=group||
       W(c,0)!=0x1c13||c[4]||!d->in.data||d->in.offset!=4||
       d->in.len!=(group?208:452)||d->in.extra!=(group?0x1a10:0)||
       d->out.data||d->out.offset||d->out.len||d->out.extra)return 0x1f;
    Curve*t=(Curve*)new_pool391(0,sizeof(*t),group?0x37435256:0x37434c4b);
    if(!t)return 0x51;
    zero391(t,sizeof(*t));
    t->refs=2;t->status=0x56;t->g=g;t->p=p;t->callback=cb;t->arg=arg;
    U rc;
    if(group){
        B*cpu=0;
        rc=pmu_acquire391(g,p,&cpu);
        if(!rc){
            t->lease=1;
            rc=convert(cpu+0x36308,d->in.data);
        }
        if(rc)goto fail;
        __sync_synchronize();
        t->request[0]=19;t->request[3]=255;t->request[12]=7;
        envelope391(t->cmd,t->reply,&t->data,t->request,16,3);
    }else{
        rc=runtime(g,t->request,d->in.data);
        if(rc)goto fail;
        W(t->cmd,0)=0x1c13;
        t->data.in.data=t->request;t->data.in.offset=4;t->data.in.len=324;
    }
    rc=fn(g,p,t->cmd,group?t->reply:0,&t->data,1,complete,(B*)t,seq,timer);
    U done=__atomic_load_n(&t->done,__ATOMIC_ACQUIRE);
    if(rc&&!done)goto fail;
    if(!rc&&sync)rc=done?t->status:0x56;
    drop(t);
    return rc;
fail:
    release(t);drop(t);drop(t);
    return rc;
}
U curve_sync391(COMMAND_ARGS){return post(native_sync(p),1,FORWARD_ARGS);}
U curve_async391(COMMAND_ARGS){return post(native_submit(p),0,FORWARD_ARGS);}
