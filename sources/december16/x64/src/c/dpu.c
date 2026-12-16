/* Display Falcon protocol for 01698d1a. XP 368.81 AMD64 owns the
 * queues, ISR, timers, DMA mappings and display lifecycle. */
#include "fw391.h"
extern B *native_move(B*,const B*,A);
static B *metadata(B*dpu) {
    B*t;
    if(!dpu||!(t=P(dpu,0x1c0))||!(t=P(t,0xf0))||!P(t,0x370)||
       D(P(t,0x370),12)!=0x01698d1a)return 0;
    return t;
}
typedef U (*Parser)(B*,B*,B*);
U dpu_parse(B*g,B*dpu,B*in){
    B f[24],*t;
    Parser parse=(Parser)P(dpu,0x430);
    if(!late(g)||!(t=metadata(dpu))||D(t,0x4d0)!=1||D(t,0x3f0)!=0x627000)
        return parse(g,dpu,in);
    if(!in||D(in,0)!=0x42002||W(in,4)!=0x200||W(in,14)!=0||W(in,22)!=0x100)
        return 0x40;
    U a=D(in,8),n=W(in,12),b=D(in,16),m=W(in,20);
    if((a|b|D(in,24))>65535||((a|b|m|n)&3)||m<4||n<4||
       a+n>65536||b+m>65536||(a+n>b&&b+m>a)) return 0x40;
    D(f,0)=0x41802;
    D(f,4)=D(in,4);
    W(f,8)=n; W(f,10)=a; W(f,12)=0;
    W(f,14)=m; W(f,16)=b; W(f,18)=0x200;
    W(f,20)=W(in,24); W(f,22)=W(in,28);
    return parse(g,dpu,f);
}
typedef U (*Read)(B*,U,U,U);
typedef void (*Write)(B*,U,U,U,U);
U dpu_routing(B*g,U rc){
    if(late(g)){
        for(U i=0;i<3;i++){
            U reg=i==0?0x6100b8:i==1?0x610108:0x610168;
            U v=((Read)P(g,0x3b8))(g,0,0,reg);
            ((Write)P(g,0x380))(g,0,0,reg,i==2?v|0x200:v&~0x200u);
        }
    }
    return rc;
}
static B *raw(B*d,U i){return P(d,0x1d10+40*i);}
static int owned(B*d,U i){
    B*p=raw(d,i),*m=P(d,0x1cf8+40*i);
    return p&&m&&(A)p<=~(A)0-0x1cb8&&D(m,0x20)>=0x1cb8;
}
static int accepts(B*g,B*d,B*c,B*s,U i,int unload){
    if(!d||!c||!s||i>1||!late(g)||!metadata(P(d,0x1cb0))||D(d,0x1788)>4||
       !owned(d,i)||raw(d,i)!=s||(unload&&i==0&&!owned(d,1)))return 0;
    A a=(A)raw(d,0),b=(A)raw(d,1);
    if(a&&b&&((a<b?b-a:a-b)<0x1cb8))return 0;
    return 1;
}
/* The two views share a single allocation and have disjoint spans.
 * Retain the XP-only fields from the last committed CPU snapshot. */
static B *convert(B*d,B*c,B*src){
    B*prior=P(c,0x1020),*result=src+0x1000,*dst=result;
    if(!(owned(d,0)&&prior==raw(d,0)+0x1000)&&
       !(owned(d,1)&&prior==raw(d,1)+0x1000))prior=c+0xe4;
    if(dst!=prior)native_move(dst,prior,0xcb8);
    for(U i=0;i<4;i++){
        native_move(dst,src,0xf0);
        native_move(dst+0xf0,src+0x108,0x2c);
        src+=0x14c; dst+=0x11c;
    }
    for(U i=0;i<4;i++){
        native_move(dst,src,0x8c);
        native_move(dst+0x8c,src+0xa4,0x10);
        src+=0xc0; dst+=0x9c;
    }
    native_move(dst,src,0x1d8);
    return result;
}
B*dpu_current(B*g,B*d,B*c,B*src){
    if(d&&accepts(g,d,c,src,d[0x1d48],0))return convert(d,c,src);
    return src;
}
B*dpu_inline(B*g,B*d,B*c,B*src){
    B*dst=c+0xe4;
    if(accepts(g,d,c,src,d[0x1d48],1)){
        B*v=convert(d,c,src);
        B*r=native_move(dst,v,0xcb8);
        P(c,0x1020)=v;
        return r;
    }
    return native_move(dst,src,0xcb8);
}
B*dpu_handoff(B*g,B*d,B*c,B*src){
    B*dst=raw(d,1);
    if(d[0x1d48]==0&&accepts(g,d,c,src,0,1)){
        native_move(dst,src,0xa0c);
        native_move(dst+0x1000,src+0x1000,0xcb8);
        return dst+0x1000;
    }
    native_move(dst,src,0xcb8);
    return dst;
}
