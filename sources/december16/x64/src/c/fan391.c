#include "board391.h"
/* Native XP groups have two banks each. The 391 device table grows from
   64 to 80 bytes per row. Expand in place, starting at the last slot. */
enum { FAN=0x1e78,DEV=0x1300,CTRL=0x1738,BANK=0x218,LOADED=0x12fa };
enum { DEVICE=0,CONTROLLER=1,LOAD=2,QUERY=3 };
typedef U (*Serializer)(B*,B*,B*);
typedef struct {
    U refs,done,rc,lease,kind,mask;
    B*g,*p,*fan,*surface;
    B rpc[16],cmd[28],ack[48],types[16],result[528];
    Transfer391 data;
} Fan;
static U serialize(B*g,B*fan,U which,U kind,B*out){
    B*h=fan+(kind?CTRL:DEV)+which*BANK;
    U mask=D(h,0);
    if(!P(h,8)||h[24]!=32||!P(h,0x98))return 0x1f;
    for(U i=0;i<32;i++)if(mask&(1u<<i)){
        B*o=object391(h,i);
        if(!o||!P(o,0x18)||(*o!=1&&(kind||*o!=2)))return 0x1f;
        if(kind&&(D(o,0x80)==D(o,0x74)||D(o,0x8c)==D(o,0x80)))return 0x1f;
    }
    zero391(out,kind?0xc10:0xa10);
    U rc=((Serializer)P(h,0x98))(g,h,out);
    if(rc)return rc;
    if(kind){
        for(U i=0;i<32;i++)if(mask&(1u<<i)){
            B*r=out+16+96*i;
            /* November 9 moves the existing cooler index, not a constant.
               Older XP policy entries supply no separate thermal selector. */
            r[6]=r[4];r[7]=0;W(r,4)=W(r,2);
            r[2]=r[1];r[1]=0;r[3]=255;
        }
    }else for(U i=32;i-->0;){
        B*r=out+16+64*i,*z=out+16+80*i;
        if(!(mask&(1u<<i))){zero391(z,80);continue;}
        B type=r[0],control=r[1],pwm=r[2];
        for(U j=64;j>4;j--)z[j+3]=r[j-1];
        z[0]=type;z[1]=0;z[2]=control;z[3]=pwm;
        D(z,4)=object391(h,i)[0x81];zero391(z+68,12);
    }
    return 0;
}
static U decode(Fan*t){
    const B*s=t->surface;
    if(s[0]!=1||s[1]||s[3]||s[2]>32||D(s,4)!=t->mask)return 0x56;
    for(U i=0;i<16;i++)if(t->mask&(1u<<i)){
        if(i>=s[2]||s[16+32*i]!=t->types[i])return 0x56;
    }
    for(U i=0;i<16;i++)if(t->mask&(1u<<i))copy391(t->result+16+32*i,s+16+32*i,32);
    return 0;
}
static void release(Fan*t){
    if(__sync_bool_compare_and_swap(&t->lease,1,0))pmu_release391(t->g,t->p);
}
static void drop(Fan*t){
    if(!__sync_sub_and_fetch(&t->refs,1))free_pool391(t);
}
static U abort_job(Fan*t,U rc){
    release(t);drop(t);drop(t);
    return rc;
}
static void complete(B*g,B*m,B*ctx,U seq,U rc){
    Fan*t=(Fan*)ctx;
    U load=t->kind==LOAD,get=t->kind==QUERY;
    if(!rc){
        if(!load&&(t->rpc[12]!=(get?0:t->kind)||t->rpc[13]!=get))rc=0x56;
        else rc=result391(m,t->rpc,18,load,0);
    }
    if(!rc){
        if(get)rc=decode(t);
        else W(t->fan,LOADED+(load?0:2+2*t->kind))=0x101;
    }
    release(t);
    t->rc=rc;
    __atomic_store_n(&t->done,1,__ATOMIC_RELEASE);
    drop(t);
}
static U request(B*g,B*fan,U bank,U kind,B*payload,B*ctx){
    U get=kind==QUERY,load=kind==LOAD;
    if(!g||!fan||P(g,FAN)!=fan||bank>1)return get?0x3d:0x1f;
    B*p=P(g,0x1ef0),*h=fan+DEV;
    U mask=0;
    if(get){
        if(!payload||!ctx||!P(ctx,8))return 0x3d;
        mask=D(payload,4);
        if(!p||!P(h,8)||!h[4]||h[24]!=32||h[25]>=32||(mask&~D(h,0))||(mask>>16))return 0x1f;
    }else{
        if(!p)return 0x40;
        if(load){
            if(D(fan,LOADED+2)!=0x01010101)return 0x1f;
            W(fan,LOADED)=0;
        }else{
            h=fan+(kind?CTRL:DEV);
            if(!h[4]||h[25]==255)return 0x56;
        }
    }
    Fan*t=(Fan*)new_pool391(0,sizeof(*t),get?0x3751464e:0x374e4146);
    if(!t)return 0x51;
    zero391(t,sizeof(*t));
    t->refs=2;t->rc=0x56;t->g=g;t->p=p;t->fan=fan;t->kind=kind;t->mask=mask;
    if(get){
        copy391(t->result,payload,528);
        for(U i=0;i<16;i++)if(mask&(1u<<i)){
            B*o=object391(h,i);
            if(!o||(*o!=1&&*o!=2))return abort_job(t,0x1f);
            t->types[i]=*o;
        }
    }
    U rc=0;
    if(!load){
        B*cpu=0;
        rc=pmu_acquire391(g,p,&cpu);
        if(rc)return abort_job(t,rc);
        t->lease=1;
        t->surface=cpu+(get?0x1630:kind?0xa20:0x10);
        if(get){
            zero391(t->surface,0x410);
            t->surface[0]=1;t->surface[2]=h[25]+1;D(t->surface,4)=mask;t->rpc[13]=1;
        }else{
            rc=serialize(g,fan,bank,kind,t->surface);
            if(rc)return abort_job(t,rc);
            t->rpc[12]=kind;
        }
        __sync_synchronize();
    }
    t->rpc[0]=18;t->rpc[1]=load;t->rpc[3]=255;
    envelope391(t->cmd,t->ack,&t->data,t->rpc,load?12:16,18);
    A timer[8]={0};
    U seq=0;
    if(!get)((Begin391)P(g,0x2b8))(g,0,(B*)timer,0);
    rc=native_sync(p)(g,p,t->cmd,t->ack,&t->data,1,complete,(B*)t,&seq,get?P(ctx,8):(B*)timer);
    U done=__atomic_load_n(&t->done,__ATOMIC_ACQUIRE);
    if(rc&&!done)return abort_job(t,rc);
    if(!rc)rc=done?t->rc:0x56;
    /* A delayed completion can write only the pool copy, never the
       caller's expired stack. Publish the result only on synchronous success. */
    if(!rc&&get){
        copy391(payload,t->result,528);
        ctx[16]=18;ctx[17]=8;ctx[20]=4;ctx[21]=1;
        __sync_synchronize();ctx[0]=1;
    }
    drop(t);
    return rc;
}
U fan_device391(B*g,B*f,B bank){return request(g,f,bank,DEVICE,0,0);}
U fan_control391(B*g,B*f,B bank){return request(g,f,bank,CONTROLLER,0,0);}
U fan_load391(B*g,B*f){return request(g,f,0,LOAD,0,0);}
U fan_query391(B*g,B*f,B*payload,B*ctx){return request(g,f,0,QUERY,payload,ctx);}
