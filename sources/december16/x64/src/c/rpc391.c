#include "rpc391.h"
/* XP first tracks the full command and copyback span, then hands the
 * Falcon a compact RPC envelope. Use the native sequence and allocator. */
static U marker(B unit){
    switch(unit){
        case 10:return 1;
        case 17:return 2;
        case 19:return 3;
        case 4:return 4;
        case 20:return 5;
        case 12:case 13:case 14:case 18:case 24:return unit;
        default:return 0;
    }
}
static int tagged(B*c){
    U id=marker(c[0]);
    return id&&c[1]==28&&D(c,4)==(0x37410080u|(id<<8));
}
static int sized(B unit,U n){
    switch(unit){
        case 24:return n==12||n==16||n==208;
        case 14:return n==12||n==16||n==404;
        case 18:return n==12||n==16;
        case 20:return n==16||n==48||n==156;
        case 4:case 12:return n==24;
        case 13:case 19:return n==16;
        case 17:return n==12||n==36||n==160||n==164;
        case 10:return n==16||n==20;
        default:return 0;
    }
}
U queue391(B*g,B*f,U q,B*c,B*time){
    Enqueue391 send=(Enqueue391)P(f,0x78);
    if(c&&tagged(c)&&late(g)){
        U n=W(c,8),loc=D(c,12);
        if(!sized(*c,n)||(loc&3))return 0x1f;
        c[1]=12;c[2]=1;
        c[5]=(*c==4||(*c==17&&n!=36))?2:0;
        W(c,6)=n;D(c,8)=loc;
    }
    return send(g,f,q,c,time);
}
static U workspace(B*r){
    if(r[1]||r[2]||r[13]>1)return 0;
    U k=r[12],get=r[13];
    switch(*r){
        case 13:
            if(get)return k==4?48:0;
            if(k==0)return 80;
            if(k==1)return 96;
            if(k==2||k==3)return 32;
            if(k==4)return 48;
            if(k==5)return 64;
            break;
        case 14:
            if(k==0||k==2)return get?48:32;
            if(k==1&&!get)return 48;
            break;
        case 18:
            if(k==0)return get?32:80;
            if(k==1&&!get)return 96;
            break;
        case 19:
            if(k==7)return 784;
            if(k==0)return get?32:144;
            if(k==1&&!get)return 48;
            if(k==6&&!get)return 272;
            break;
        case 20:
            if(!get)return k==0?16:k==1?32:k==2?80:0;
            break;
        case 24:
            if(!get&&k<3)return 32+16*k;
            break;
    }
    return 0;
}
U reserve391(B*g,B*p,B*a,B*h,B*time,Transfer391*d){
    U extra=0;
    if(g&&D(g,0xcb0)==0x130&&(D(g,0xcac)==7||D(g,0xcac)==8)&&
       P(g,0x1ef0)==p&&late(g)&&d&&d->in.data&&d->in.data==d->out.data&&
       d->in.offset==4&&d->out.offset==4&&d->in.len==16&&d->out.len==16&&
       !d->in.extra&&!d->out.extra&&W(a,0)==16&&tagged(a-8)&&a[-8]==*d->in.data)
        extra=workspace(d->in.data);
    if(extra)W(a,0)=16+extra;
    U rc=((Reserve391)P(p,0x388))(g,p,a,h,time);
    if(extra)W(a,0)=16;
    return rc;
}
struct Acr {
    U refs,done;
    Done391 callback;
    B*arg;
    B rpc[24],cmd[28],reply[48];
    Transfer391 transfer;
    U op,fn,res;
};
static void drop(struct Acr*c){
    if(!__sync_sub_and_fetch(&c->refs,1))free_pool391(c);
}
static void complete(B*g,B*ack,B*ctx,U handle,U result){
    struct Acr*c=(struct Acr*)ctx;
    __atomic_store_n(&c->done,1,__ATOMIC_RELEASE);
    if(!result){
        if(!ack||ack[0]!=10||ack[1]<4||c->rpc[0]!=10||c->rpc[1]!=c->fn||
           c->rpc[2]||(c->op==1&&c->res!=D(c->rpc,12)))result=0x56;
        else result=fw_result(c->rpc[3]);
    }
    U msg[3]={0xc0a,c->op,result?result:c->res};
    if(c->callback)c->callback(g,(B*)msg,c->arg,handle,result);
    drop(c);
}
U acr391(B*g,B*p,B*cmd,B*reply,Transfer391*d,U queue,Done391 cb,B*arg,U*seq,B*time){
    Submit391 call=native_submit(p);
    if(!late(g)||!cmd||reply||d||cmd[0]!=10||cmd[4]>2||cmd[1]!=(cmd[4]==2?12:16))
        return call(g,p,cmd,reply,d,queue,cb,arg,seq,time);
    struct Acr*c=(struct Acr*)new_pool391(0,sizeof(*c),0x37415243);
    if(!c)return 0x51;
    for(U i=0;i<sizeof(*c);i++)((B*)c)[i]=0;
    c->refs=2;c->callback=cb;c->arg=arg;c->op=cmd[4];
    c->fn=c->op==1?2:c->op==2?1:0;
    D(c->rpc,0)=0xff00000a|(c->fn<<8);
    D(c->rpc,12)=D(cmd,c->op==1?12:8);
    if(c->op!=2)D(c->rpc,16)=D(cmd,c->op==1?8:12);
    if(c->op==1)c->res=D(cmd,12);
    W(c->cmd,0)=0x1c0a;D(c->cmd,4)=0x37410180;
    bind_rpc(&c->transfer,c->rpc,c->op==2?16:20);
    c->reply[1]=48;
    U rc=call(g,p,c->cmd,c->reply,&c->transfer,queue,complete,(B*)c,seq,time);
    if(rc&&!__atomic_load_n(&c->done,__ATOMIC_ACQUIRE))drop(c);
    drop(c);
    return rc;
}
