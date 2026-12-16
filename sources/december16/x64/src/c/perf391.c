#include "commands391.h"
typedef B (*MapDomain)(B*,B*,U);
static U info391(B*g,const B*src,B*z){
    if(src[4]>1)return 0x1f;
    if(!src[4])return 0;
    U f=D(src,8);
    if(src[6]!=3||src[7]||(f&~0x0107ffffu))return 0x1f;
    B*info=P(g,0x1e88),*perf=P(g,0x1e80),*pmu=P(g,0x1ef0);
    if(!info||!perf||!pmu||!P(info,0x3d8))return 0x1f;
    f&=0xffff0000u;
    if(D(perf,0x2325c)&&perf[0xae2])f|=0x20000u;
    for(U i=0;i<7;i++)z[149+i]=255;
    for(U i=0;i<4;i++){
        U slot=i?i+3:0;
        B id=((MapDomain)P(info,0x3d8))(g,info,i?i+1:0);
        z[149+slot]=id;
        if(id!=255)f|=1u<<slot;
    }
    D(z,12)=f;
    copy391(z+16,src+12,8);
    D(z,28)=15;
    copy391(z+32,src+108,16);
    copy391(z+48,src+149,54);
    U j=0;
    while(j<30&&src[20+j])j++;
    if(j==30)return 0x1f;
    copy391(z+102,src+20,30);
    B*object=P(pmu,0xd90);
    if(object){
        U offset=D(object,8);
        if(offset>0xffffffu)return 0x1f;
        if(Q(src,204)!=Q(object,0x28)||D(src,212)!=(offset|((U)object[0x30]<<24)))return 0x56;
    }else if(Q(src,204)||D(src,212))return 0x56;
    copy391(z+132,src+204,12);
    z[144]=1;
    if(f&0x1000000)z[145]=src[5];
    z[148]=5;
    return 0;
}
U perf391(COMMAND_ARGS){
    Submit391 send=native_sync(p);
    if(!late(g))return send(FORWARD_ARGS);
    if(!c||!r||!seq||!timer||q!=1||cb||arg||W(c,0)!=0x1c1a||c[4]!=2||
       !inplace391(d,216))return 0x1f;
    B*src=d->in.data;
    U op=src[0],fn,n=16;
    if(W(src,2))return 0x1f;
    switch(op){
        case 0:case 1:case 2:fn=op+3;break;
        case 5:fn=7;n=48;break;
        case 6:fn=8;n=156;break;
        case 10:fn=2;break;
        default:return 0x1f;
    }
    B rpc[156]={20,0,0,255},cmd[28]={0},ack[48]={0};
    rpc[1]=fn;
    if(op==6){
        U rc=info391(g,src,rpc);
        if(rc)return rc;
    }else copy391(rpc+12,src+4,n-12);
    Transfer391 pair;
    envelope391(cmd,ack,&pair,rpc,n,5);
    src[1]=0;
    U rc=send(g,p,cmd,ack,&pair,1,0,0,seq,timer);
    if(rc)return rc;
    rc=result391(ack,rpc,20,fn,0);
    if(rc)return rc;
    if(op!=6)copy391(src+4,rpc+12,n-12);
    src[1]=1;
    return 0;
}

extern U pmu_acquire391(B*,B*,B**);
extern void pmu_release391(B*,B*);
extern U xp_serialize391(B*,B*,B*);
typedef void (*Timer)(B*,U,B*,U);
struct Table {
    U refs,done,status,lease;
    B *g,*p;
    U kind;
    B rpc[16],cmd[28],ack[48];
    Transfer391 data;
};
static void drop(struct Table*t){
    if(!__sync_sub_and_fetch(&t->refs,1))free_pool391(t);
}
static void release(struct Table*t){
    if(__sync_bool_compare_and_swap(&t->lease,1,0))pmu_release391(t->g,t->p);
}
static void complete(B*g,B*msg,B*arg,U seq,U rc){
    struct Table*t=(struct Table*)arg;
    if(!rc){
        if(t->rpc[12]!=t->kind||t->rpc[13])rc=0x56;
        else rc=result391(msg,t->rpc,20,0,0);
    }
    release(t);
    t->status=rc;
    __atomic_store_n(&t->done,1,__ATOMIC_RELEASE);
    drop(t);
}
U perf_table391(B*g,B*perf,U kind){
    if(!g||!perf||kind>2)return 0x1f;
    B*p=P(g,0x1ef0);
    if(!p)return 0x40;
    if(!perf[0x80c8]||(kind==2&&(!p[0x955]||!D(perf,0x7c30))))return 0x56;
    B*group=perf+(kind==0?0x77f8:kind==1?0x7a18:0x7c40);
    U n=kind==0?0x210:kind==1?0x410:0xa10;
    U offset=kind==0?0x5f48:kind==1?0x5b38:0x6368;
    if(!group[4]||!D(group,0)||(kind<2&&group[25]==255))return 0x56;
    struct Table*t=(struct Table*)new_pool391(0,sizeof(*t),0x37545046);
    if(!t)return 0x51;
    zero391(t,sizeof(*t));
    t->refs=2;t->status=0x56;t->g=g;t->p=p;t->kind=kind;
    B*cpu=0;
    U rc=pmu_acquire391(g,p,&cpu);
    if(rc)goto fail;
    t->lease=1;
    zero391(cpu+offset,n);
    rc=xp_serialize391(g,group,cpu+offset);
    if(rc)goto fail;
    __sync_synchronize();
    t->rpc[0]=20;t->rpc[3]=255;t->rpc[12]=kind;
    envelope391(t->cmd,t->ack,&t->data,t->rpc,16,5);
    U seq=0,timer[16]={0};
    ((Timer)P(g,0x2b8))(g,0,(B*)timer,0);
    rc=native_sync(p)(g,p,t->cmd,t->ack,&t->data,1,complete,(B*)t,&seq,(B*)timer);
    if(rc){
        if(!__atomic_load_n(&t->done,__ATOMIC_ACQUIRE))goto fail;
    }else rc=__atomic_load_n(&t->done,__ATOMIC_ACQUIRE)?t->status:0x56;
    drop(t);
    return rc;
fail:
    release(t);
    drop(t);
    drop(t);
    return rc;
}
