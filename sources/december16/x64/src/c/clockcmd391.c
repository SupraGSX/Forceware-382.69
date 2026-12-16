#include "board391.h"
/* The GET/SET clock paths use a native command with embedded result bytes,
   separate from the RPC envelopes used by board-object groups. */
static U index391(U old){
    switch(old){
    case 4:case 6:return old;
    case 16:case 18:case 19:case 20:case 23:case 24:case 25:return old-4;
    default:return 32;
    }
}
static int clean(const B*b,U i,U n){
    for(;i<n;i++)if(b[i])return 0;
    return 1;
}
static U single(U mask){
    if(!mask||(mask&(mask-1)))return 0;
    U i=index391((U)__builtin_ctz(mask));
    return i<32?1u<<i:0;
}
static U set391(B*g,B*old,B*z){
    B*v=P(g,0x1eb8);
    U n=D(old,8),used=0;
    if(D(old,4)||!n||n>12)return 0x1f;
    z[8]=n;
    for(U i=0;i<n;i++){
        B*e=old+12+16*i,*t=z+12+20*i;
        U mask=D(e,0),bit=single(mask),source=D(e,8);
        if(!bit||(used&mask)||(source&&source!=0x200&&source!=0x400)||
           (D(e,12)&~0xff00u))return 0x1f;
        used|=mask;
        D(t,0)=bit;D(t,4)=D(e,4);D(t,8)=source;D(t,16)=D(e,12);
    }
    if(!clean(old,12+16*n,204))return 0x1f;
    n=D(old,204);used=0;
    if(n>2||(n&&(!v||!P(v,0x228))))return 0x1f;
    z[252]=n;
    for(U i=0;i<n;i++){
        B*e=old+208+12*i,*t=z+256+12*i;
        if(D(e,0)!=e[0])return 0x1f;
        U rail=((Rail391)P(v,0x228))(g,v,e[0]);
        if(rail>=32||(used&(1u<<rail))||!(D(v,0x5a0)&(1u<<rail)))return 0x1f;
        used|=1u<<rail;
        t[0]=rail;copy391(t+4,e+4,8);
    }
    return clean(old,208+12*n,232)?0:0x1f;
}
static U ack391(B*old,B*z){
    U n=old[8];
    if(D(z,4)||D(z,8)!=n||D(z,252)!=D(old,204))return 0x56;
    for(U i=0;i<n;i++){
        B*t=z+12+20*i;
        if(D(t,0)!=single(D(old,12+16*i))||D(t,12))return 0x56;
    }
    copy391(old+1,z+1,3);
    for(U i=0;i<n;i++){
        B*e=old+12+16*i,*t=z+12+20*i;
        copy391(e+4,t+4,8);D(e,12)=D(t,16);
    }
    return 0;
}
U clockcmd391(COMMAND_ARGS){
    Submit391 send=native_sync(p);
    if(!late(g))return send(FORWARD_ARGS);
    if(!send||!c||!r||W(c,0)!=0x1c1c||c[4]!=1||r[1]!=48||q!=1||cb||arg||
       !inplace391(d,0xe8))return 0x1f;
    B*old=d->in.data;
    B z[0x118]={0},cmd[28]={13,28};
    U op=D(old,0),mask=D(old,4),mapped=0;
    if(op==1){
        U rc=set391(g,old,z);
        if(rc)return rc;
    }else if(op==2){
        U sub=mask,flags=D(old,8);
        if(sub==2||sub==4){
            if(flags!=(sub==2?0x18:4)||D(old,12))return 0x1f;
        }else if(sub==3){
            B*clk=P(g,0x1e70);
            if(!clk||(flags&~2u)||D(old,12)!=D(clk,0x4cb8)||
               (old[16]!=0&&old[16]!=4)||old[17]!=0xa1||W(old,18))return 0x1f;
        }else return 0x1f;
        if(!clean(old,sub==3?20:16,232))return 0x1f;
        copy391(z,old,232);z[0]=1;z[17]=0;
    }else if(op==3){
        if(!mask||!clean(old,8,232))return 0x1f;
        for(U i=0;i<32;i++)if(mask&(1u<<i)){
            U j=index391(i);
            if(j>=32)return 0x1f;
            mapped|=1u<<j;
        }
        z[0]=2;D(z,4)=mapped;
    }else return 0x1f;
    Transfer391 pair;
    bind_rpc(&pair,z,sizeof(z));
    U rc=send(g,p,cmd,r,&pair,1,0,0,seq,timer);
    if(rc)return rc;
    if(r[0]!=13||r[1]<4||r[1]>48||z[0]!=op-1||z[1]!=1)return 0x56;
    if(op==1)return ack391(old,z);
    if(op==3){
        if(z[2]!=1||z[3]||D(z,4)!=mapped)return 0x56;
        D(old,0)=D(z,0);old[0]=3;
        for(U i=0;i<32;i++)if(mask&(1u<<i))D(old,8+4*i)=D(z,8+4*index391(i));
    }else{
        copy391(old,z,232);old[0]=2;
    }
    return 0;
}
