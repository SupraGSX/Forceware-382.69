#include "board391.h"
U volt_table391(B*g,B*group,const B*src,B*dst){
    B*v=P(g,0x1eb8);
    U k=group[33],n=k==1?0x610:0x410,step=k==1?48:32;
    if(!v||k>2||group!=v+volt_group(k)||group[24]!=32||group[32]!=14||
       D(group,44)!=n||src[0]!=1||D(src,4)!=D(group,0))return 0x1f;
    for(U i=0;i<32;i++)if(active391(src,i)){
        const B*r=src+16+i*step;
        if(r[0]!=(k==1?3:1)||(!k&&D(r,28)))return 0x1f;
    }
    copy391(dst,src,n);
    if(k==1)return 0;
    for(U i=0;i<32;i++)if(active391(src,i)){
        const B*r=src+16+32*i;
        B*z=dst+16+32*i;
        if(k==2){z[1]=0;z[2]=r[1];}
        else{
            zero391(z,32);
            z[0]=r[0];
            copy391(z+2,r+1,7);
            z[9]=255;
            copy391(z+12,r+8,20);
        }
    }
    return 0;
}

/* Validate the entire XP domain list before exposing it to the firmware.
   Keep the adapter's policy selection, voltage targets and minima. */
static U rail_list(B*g,const B*old,B*rpc){
    B*v=P(g,0x1eb8);
    U n=old[8],op=old[0],used=0;
    if(D(old,0)!=op||old[5]||W(old,6)||!n||n>32||D(old,8)!=n||
       !v||!P(v,0x228))return 0x1f;
    if(op==1){
        if(old[4])return 0x1f;
    }else{
        if(!P(v,0x2f8))return 0x1f;
        U id=((Rail391)P(v,0x2f8))(g,v,1);
        if(id>=32||old[4]!=id||!(D(v,0x9d8)&(1u<<id)))return 0x1f;
    }
    rpc[1]=op==2?1:4;
    rpc[3]=255;rpc[12]=1;rpc[16]=n;
    for(U i=0;i<32;i++)rpc[20+i*12]=255;
    for(U i=0;i<n;i++){
        const B*e=old+12+i*12;
        B*z=rpc+20+i*12;
        if(D(e,0)!=e[0]||!D(e,4)||!D(e,8)||D(e,4)<D(e,8))return 0x1f;
        U rail=((Rail391)P(v,0x228))(g,v,e[0]);
        if(rail>=32||(used&(1u<<rail))||!(D(v,0x5a0)&(1u<<rail)))return 0x1f;
        used|=1u<<rail;
        z[0]=rail;
        copy391(z+4,e+4,8);
    }
    for(U i=12+n*12;i<0x18c;i++)if(old[i])return 0x1f;
    return 0;
}
U voltage391(COMMAND_ARGS){
    Submit391 send=native_sync(p);
    if(!late(g))return send(FORWARD_ARGS);
    if(!send||!c||!r||!timer||q!=1||cb||arg||W(c,0)!=0x1c1d||c[4]!=1||
       r[1]!=48||!inplace391(d,0x18c))return 0x1f;
    B*old=d->in.data;
    U n=12;
    B rpc[0x194]={14,2},cmd[28]={0};
    if(old[0]==1||old[0]==2){
        U rc=rail_list(g,old,rpc);
        if(rc)return rc;
        n=sizeof(rpc);
    }else for(U i=0;i<0x18c;i++)if(old[i])return 0x1f;
    Transfer391 pair;
    B fn=rpc[1];
    envelope391(cmd,r,&pair,rpc,n,14);
    U rc=send(g,p,cmd,r,&pair,1,0,0,seq,timer);
    if(rc)return rc;
    if(r[1]>48)return 0x56;
    rc=result391(r,rpc,14,fn,0);
    if(rc)return rc;
    old[1]=old[2]=1;
    return 0;
}
