#include "pmgr391.h"
typedef struct {
    U refs,done;
    Done391 cb;
    B rpc[16],cmd[28],reply[48];
    Transfer391 data;
} Load;
static void drop(Load*t){
    if(!__sync_sub_and_fetch(&t->refs,1))free_pool391(t);
}
static void complete(B*g,B*m,B*ctx,U seq,U status){
    Load*t=(Load*)ctx;
    if(!status){
        if(!m||m[1]>48||D(t->rpc,12))status=0x56;
        else status=result391(m,t->rpc,24,1,0);
    }
    __atomic_store_n(&t->done,1,__ATOMIC_RELEASE);
    B legacy[8]={24,6,0,0,4};
    if(!status)legacy[5]=1;
    /* XP's existing callback owns counters and the final loaded flags. */
    t->cb(g,legacy,0,seq,status);
    drop(t);
}
U pmgr_load391(COMMAND_ARGS){
    Submit391 fn=native_submit(p);
    if(!late(g))return fn(FORWARD_ARGS);
    if(!fn||!c||r||d||q!=1||!cb||arg||!timer||!seq||W(c,0)!=0x518||c[4]!=6)return 0x1f;
    B*owner=power_of(g);
    if(!owner||!owner[AVAILABLE]||!posted(owner,4)||!posted(owner,1)||
       !posted(owner,2)||!posted(owner,5))return 0x1f;
    Load*t=(Load*)new_pool391(0,sizeof(*t),0x384c4d50);
    if(!t)return 0x51;
    zero391(t,sizeof(*t));
    t->refs=2;t->cb=cb;
    t->rpc[0]=24;t->rpc[1]=1;t->rpc[3]=255;
    envelope391(t->cmd,t->reply,&t->data,t->rpc,16,24);
    U rc=fn(g,p,t->cmd,t->reply,&t->data,1,complete,(B*)t,seq,timer);
    if(rc&&!__atomic_load_n(&t->done,__ATOMIC_ACQUIRE))drop(t);
    drop(t);
    return rc;
}
U pmgr_unload391(B*g,B*owner){
    if(!owner||power_of(g)!=owner||g[0x965])return 0x1f;
    B*p=P(g,0x1ef0);
    if(!p||!native_sync(p)||!P(g,0x2b8))return 0x1f;
    B rpc[12]={24,2,0,255},cmd[28]={0},ack[48]={0};
    Transfer391 data;
    A timer[8]={0};U h=0;
    envelope391(cmd,ack,&data,rpc,12,24);
    ((Begin391)P(g,0x2b8))(g,0,(B*)timer,0);
    U rc=native_sync(p)(g,p,cmd,ack,&data,1,0,0,&h,(B*)timer);
    if(!rc)rc=ack[1]>48?0x56:result391(ack,rpc,24,2,0);
    if(!rc)owner[ACTIVE]=0;
    return rc;
}
