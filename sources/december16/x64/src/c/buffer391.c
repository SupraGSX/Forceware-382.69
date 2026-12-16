#include "commands391.h"
/* The initialization RPC carries a Falcon address descriptor. The two
   software entries are still sent through XP's input-only PMU method. */
struct Buffer {
    U refs,done,status,op;
    Done391 notify;
    B*cookie;
    B rpc[24],data[48],cmd[28],ack[48];
    Transfer391 transfer;
};
static void drop(struct Buffer*b){
    if(!__sync_sub_and_fetch(&b->refs,1))free_pool391(b);
}
static void complete(B*g,B*msg,B*ctx,U seq,U status){
    struct Buffer*b=(struct Buffer*)ctx;
    if(!status){
        if(!b->op)status=result391(msg,b->rpc,4,0,2);
        else if(!msg||msg[0]!=4||msg[1]<12||msg[4]||!D(msg,8))status=0x56;
    }
    if(b->notify)b->notify(g,msg,b->cookie,seq,status);
    b->status=status;
    __atomic_store_n(&b->done,1,__ATOMIC_RELEASE);
    drop(b);
}
U buffer391(COMMAND_ARGS){
    Submit391 send=native_submit(p);
    if(!late(g))return send(FORWARD_ARGS);
    if(!c||!seq||!timer||r||q!=1||c[0]!=4||c[4]>1)return 0x1f;
    U op=c[4];
    if(!op){
        if(c[1]!=20||d||cb||arg)return 0x1f;
    }else if(c[1]!=28||!cb||arg||!input_only(d,4,32))return 0x1f;
    struct Buffer*b=(struct Buffer*)new_pool391(0,sizeof(*b),0x37425546);
    if(!b)return 0x51;
    zero391(b,sizeof(*b));
    b->refs=2;b->op=op;b->status=0x56;b->notify=cb;b->cookie=arg;
    if(!op){
        b->rpc[0]=4;b->rpc[2]=2;b->rpc[3]=255;
        copy391(b->rpc+12,c+8,12);
        envelope391(b->cmd,b->ack,&b->transfer,b->rpc,24,4);
    }else{
        B*obj=P(p,0xa80);
        if(!obj||!D(obj,8)||D(obj,12))goto fail;
        U capacity=D(obj,8);
        for(U i=0;i<2;i++){
            B*row=d->in.data+16*i;
            U pos=D(row,4);
            if((row[0]!=i&&row[0]!=255)||pos>capacity||D(row,8)>capacity-pos)goto fail;
        }
        copy391(b->data,d->in.data,32);
        b->data[32]=255;
        copy391(b->cmd,c,28);
        b->transfer.in.data=b->data;b->transfer.in.offset=4;b->transfer.in.len=48;
    }
    U rc=send(g,p,b->cmd,op?0:b->ack,&b->transfer,1,complete,(B*)b,seq,timer);
    if(rc&&!__atomic_load_n(&b->done,__ATOMIC_ACQUIRE))drop(b);
    drop(b);
    return rc;
fail:
    drop(b);drop(b);
    return 0x1f;
}
