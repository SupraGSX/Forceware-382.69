#include "commands391.h"

/* XP's bus command is synchronous, unlike the PERFMON and PERF load paths.
   The old response's success byte was fixed in the November 9 build. */
U bus391(COMMAND_ARGS){
    Submit391 send=native_sync(p);
    if(!late(g))return send(FORWARD_ARGS);
    if(!send||!c||r||!seq||!timer||q!=1||!cb||arg||D(c,0)!=0x1c18||
       c[4]!=10||c[5]>64||!c[5]||!input_only(d,4,3u*c[5]))return 0x1f;
    B rpc[208]={24,3},cmd[28]={0},ack[48]={0},old[6]={24,6,0,0,6,0};
    Transfer391 pair;
    rpc[12]=c[5];
    copy391(rpc+13,d->in.data,d->in.len);
    envelope391(cmd,ack,&pair,rpc,sizeof(rpc),24);
    U rc=send(g,p,cmd,ack,&pair,q,0,0,seq,timer);
    if(rc)return rc;
    rc=ack[1]>48?0x56:result391(ack,rpc,24,3,0);
    old[5]=rc==0;
    cb(g,old,arg,*seq,rc);
    return rc;
}

struct Async {
    U refs,done,status;
    B op,unit,enable;
    Done391 notify;
    B *cookie;
    B rpc[164],cmd[28],ack[48];
    Transfer391 data;
};
static struct Async*make(U tag,B unit,B op,B flags){
    struct Async*x=(struct Async*)new_pool391(0,sizeof(*x),tag);
    if(!x)return 0;
    zero391(x,sizeof(*x));
    x->refs=2;
    x->status=0x56;
    x->unit=x->rpc[0]=unit;
    x->op=x->rpc[1]=op;
    x->rpc[2]=flags;
    x->rpc[3]=255;
    return x;
}
static void drop(struct Async*x){
    if(!__sync_sub_and_fetch(&x->refs,1))free_pool391(x);
}
static void complete(B*g,B*msg,B*ctx,U seq,U status){
    struct Async*x=(struct Async*)ctx;
    if(!status)status=result391(msg,x->rpc,x->unit,x->op,x->unit==17?2:0);
    x->status=status;
    __atomic_store_n(&x->done,1,__ATOMIC_RELEASE);
    if(x->notify){
        B old[8]={26,8,0,0,0,0,0,0};
        old[4]=x->enable?5:6;
        old[5]=status==0;
        x->notify(g,old,x->cookie,seq,status);
    }
    drop(x);
}
static U post(B*g,B*p,struct Async*x,U n,U*seq,B*timer){
    envelope391(x->cmd,x->ack,&x->data,x->rpc,n,x->unit==17?2:5);
    U rc=native_submit(p)(g,p,x->cmd,x->ack,&x->data,1,complete,(B*)x,seq,timer);
    if(rc&&!__atomic_load_n(&x->done,__ATOMIC_ACQUIRE))drop(x);
    drop(x);
    return rc;
}
U perf_load391(COMMAND_ARGS){
    if(!late(g))return native_submit(p)(FORWARD_ARGS);
    if(!c||r||d||q!=1||!cb||arg||!seq||!timer||W(c,0)!=0x51a||(c[4]!=8&&c[4]!=9))return 0x1f;
    struct Async*x=make(0x374c4650,20,12,0);
    if(!x)return 0x51;
    x->notify=cb;
    x->cookie=arg;
    x->enable=x->rpc[12]=c[4]==8;
    return post(g,p,x,16,seq,timer);
}
U perfmon391(COMMAND_ARGS){
    if(!late(g))return native_submit(p)(FORWARD_ARGS);
    if(!c||!seq||!timer||r||cb||arg||q!=1||c[0]!=17)return 0x1f;
    U stop=c[1]==5&&(c[4]==1||c[4]==3);
    U start=c[1]==28&&!c[4];
    U count=stop?0:start?p[0xb3c]:c[1]==36?c[32]:0;
    if(stop){
        if(d)return 0x1f;
    }else if((start?c[5]>=2:c[1]!=36||c[4]!=2)||!count||count>10||
             !input_only(d,start?4:8,count*12))return 0x1f;
    struct Async*x=make(0x374d4650,17,stop?c[4]:start?2:0,2);
    if(!x)return 0x51;
    B*rpc=x->rpc;
    if(start)copy391(rpc+12,c+5,3);
    else if(!stop){
        D(rpc,12)=D(c,8);
        rpc[16]=c[5];rpc[17]=c[6];
        rpc[18]=c[33];rpc[19]=c[32];
    }
    for(U i=0;i<count;i++){
        B*src=d->in.data+12*i,*dst=rpc+(start?16:20)+12*i;
        dst[0]=src[0];dst[1]=src[2];
        W(dst,2)=src[1]|(start&&src[3]?0x200:0);
        copy391(dst+4,src+4,8);
    }
    return post(g,p,x,stop?12:start?160:164,seq,timer);
}
/* Direct PERFMON samples have their own XPDM entry apart from asynchronous
   start, stop, load and unload. Preserve XP's DMEM reader on every other GPU. */
extern U xp_perfmon_read(B*,B*,B*);
typedef void (*CounterTimer)(B*,U,B*,U);
U perfmon_read391(B*g,B*p,B*out) {
    if(!late(g))return xp_perfmon_read(g,p,out);
    if(!p||!out)return 0x1f;
    if(!D(p,0xafc))return 0x55;
    U n=p[0xb3c];
    if(n>12 || !P(g,0x2b8) || !native_sync(p))return 0x1f;
    U seq=0,timer[16]={0};
    B rpc[36]={17,4,0,255}, command[28]={0}, ack[48]={0};
    Transfer391 data;
    envelope391(command,ack,&data,rpc,sizeof(rpc),2);
    ((CounterTimer)P(g,0x2b8))(g,0,(B*)timer,0);
    U rc=native_sync(p)(g,p,command,ack,&data,1,0,0,&seq,(B*)timer);
    if(rc)return rc;
    if(ack[1]>sizeof(ack))return 0x56;
    rc=result391(ack,rpc,17,4,0);
    if(!rc)copy391(out,rpc+12,n*2);
    return rc;
}
