#ifndef COMMANDS391_H
#define COMMANDS391_H
#include "rpc391.h"
#define COMMAND_ARGS B*g,B*p,B*c,B*r,Transfer391*d,U q,Done391 cb,B*arg,U*seq,B*timer
#define FORWARD_ARGS g,p,c,r,d,q,cb,arg,seq,timer
static inline Submit391 native_sync(B*p){return (Submit391)P(p,0x348);}
static inline void zero391(void*p,U n){for(U i=0;i<n;i++)((B*)p)[i]=0;}
static inline void copy391(B*dst,const B*src,U n){for(U i=0;i<n;i++)dst[i]=src[i];}
static inline int input_only(Transfer391*d,U offset,U len){
    return d&&d->in.data&&d->in.offset==offset&&d->in.len==len&&!d->in.extra&&
        !d->out.data&&!d->out.offset&&!d->out.len&&!d->out.extra;
}
static inline int inplace391(Transfer391*d,U len){
    return d&&d->in.data&&d->out.data==d->in.data&&d->in.offset==4&&d->out.offset==4&&
        d->in.len==len&&d->out.len==len&&!d->in.extra&&!d->out.extra;
}
static inline void envelope391(B*c,B*ack,Transfer391*d,B*rpc,U len,B marker){
    c[0]=rpc[0]; c[1]=28; D(c,4)=0x37410080u|((U)marker<<8);
    ack[1]=48;
    bind_rpc(d,rpc,len);
}
static inline U result391(const B*ack,const B*rpc,B unit,B op,B flags){
    if(!ack||ack[0]!=unit||ack[1]<4||rpc[0]!=unit||rpc[1]!=op||rpc[2]!=flags)return 0x56;
    return fw_result(rpc[3]);
}
#endif
