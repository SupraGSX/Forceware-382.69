#include "pmgr391.h"
/* XP AMD64 PMGR: source, controller, channel and relationship objects. */
enum { SOURCES=0x898, DEVICES=0xd00, CHANNELS=0xf20, RELATIONS=0x1138, POLICIES=0x1a28 };
typedef U (*ClockRead)(B*,B*,U,U*,void*,void*,void*);
typedef U (*Record)(B*,B*,B*);
extern void power_header391(B*,U);
extern U power_row391(B*,B*,B*);
extern U power_serialize391(B*,B*,B*);
extern U gp108_power_class2(void*,void*,void*);

static int valid(B*h,int indexed,int primary){
    U count=h[24],mask=D(h,0);
    if(!count||count>32||!P(h,8)||(count<32&&(mask>>count)))return 0;
    for(U i=0;i<count;i++)if(mask&(1u<<i)){
        B*o=object391(h,i);
        if(!o||!P(o,24)||(indexed&&o[1]!=i)||(primary&&*o!=2&&*o!=4))return 0;
    }
    return 1;
}
static U sources(B*g,B*w,B*out){
    B*h=w+SOURCES,*clk=P(g,0x1e70),*v=P(g,0x1eb8);
    U mask=D(h,0),live=mask,values[3]={0};
    if(!clk||!v||!P(clk,0x658)||!P(v,0x228))return 0x1f;
    for(U i=0;i<h[24];i++)if(mask&(1u<<i)){
        U t=*object391(h,i);
        if(t==0x30)live&=~(1u<<i);
        else if(t!=2&&t!=4&&t!=6&&t!=7&&t!=8&&t!=9)return 0x1f;
    }
    U rc=((ClockRead)P(clk,0x658))(g,clk,23,values,0,0,0);
    if(rc)return rc;
    if(!values[0])return 0x1f;
    B rail=((Rail391)P(v,0x228))(g,v,1);
    if(rail==255)return 0x1f;
    power_header391(out,mask);
    D(out,4)=live;out[8]=w[0x2078];D(out,12)=values[0];
    for(U i=0;i<h[24];i++)if(live&(1u<<i)){
        B*z=out+16+48*i;
        rc=power_row391(g,object391(h,i),z);
        if(rc)return rc;
        for(U j=28;j>12;j-=4)D(z,j)=D(z,j-4);
        D(z,12)=rail;
    }
    return 0;
}
static U channels(B*g,B*w,B*out){
    B*h=w+CHANNELS,*r=w+RELATIONS,*src=w+SOURCES;
    if(!valid(h,1,0)||!valid(r,1,0)||!valid(src,1,0))return 0x1f;
    U mask=D(h,0);
    for(U i=0;i<h[24];i++)if(mask&(1u<<i)){
        B*o=object391(h,i);
        if(*o!=5&&*o!=6&&*o!=8&&*o!=9)return 0x1f;
        if(*o==8){
            U id=o[0x70];
            if(id>=src[24]||!(D(src,0)&(1u<<id))||*object391(src,id)==0x4b)return 0x1f;
        }
    }
    for(U i=0;i<r[24];i++)if(D(r,0)&(1u<<i)){
        B*o=object391(r,i);
        if(*o||o[0x40]>=h[24]||!(mask&(1u<<o[0x40])))return 0x1f;
    }
    zero391(out,0xc40);
    copy391(out,w+0x1358,32);copy391(out+0x830,w+0x1778,16);
    power_header391(out,mask);D(out,28)=D(w,0x1354);D(out,32)=mask;
    power_header391(out+0x830,D(r,0));
    for(U section=0;section<2;section++){
        B*group=section?r:h;
        U step=section?32:64;
        for(U i=0;i<group[24];i++)if(D(group,0)&(1u<<i)){
            B*o=object391(group,i);
            B tmp[64]={0};
            U rc=((Record)P(o,24))(g,o,tmp);
            if(rc)return rc;
            B*z=out+(section?0x840:0x30)+i*step;
            copy391(z,tmp,step);z[1]=0;z[2]=tmp[1];
            if(!section)z[3]=i;
        }
    }
    return 0;
}
static U format(B*g,B*w,B*out,U kind,U size){
    if(kind==2)return channels(g,w,out);
    zero391(out,kind==5?0xe60:size);
    if(kind==1)return sources(g,w,out);
    if(kind==5)return gp108_power_class2(g,w,out);
    D(out,8)=D(w,0xcf8);
    return power_serialize391(g,w+DEVICES,out);
}
static U send(B*g,B*p,B*out,U kind){
    B cmd[28]={24,28},ack[48]={0,48},rpc[16]={24,0,0,255};
    Transfer391 pd={0};
    U id=kind==4?0:kind==1?1:2;
    B legacy=kind==2||kind==6;
    if(legacy){
        cmd[7]=kind==2?1:3;
        pd.in.data=out;pd.in.offset=4;pd.in.len=kind==2?64:24;pd.in.extra=kind==2?0xc40:0;
    }else{
        rpc[12]=id;
        envelope391(cmd,ack,&pd,rpc,16,24);
    }
    A timer[8]={0};U seq=0;
    __sync_synchronize();
    ((Begin391)P(g,0x2b8))(g,0,(B*)timer,0);
    U rc=native_sync(p)(g,p,cmd,ack,&pd,1,0,0,&seq,(B*)timer);
    if(rc)return rc;
    if(legacy)return W(ack,0)==0x818&&!ack[4]&&ack[5]==1&&!ack[6]&&ack[7]==(kind==2?1:3)?0:0x56;
    if(D(rpc,12)!=id)return 0x56;
    return result391(ack,rpc,24,0,0);
}
U power_table391(B*g,B*w,B kind,H width,H size,B*src){
    if(!g||!w||!src||power_of(g)!=w)return 0x1f;
    B*p=P(g,0x1ef0);
    if(!p||!native_sync(p)||!P(g,0x2b8))return 0x1f;
    if(kind==6){
        if(width!=24||size||D(src,0)!=1)return 0x1f;
        B*payload=new_pool391(0,24,0x38315750);
        if(!payload)return 0x51;
        copy391(payload,src,24);
        payload[5]=0;W(payload,6)=0;W(payload,18)=0;
        U rc=send(g,p,payload,kind);
        if(!rc)mark(w,kind);
        free_pool391(payload);
        return rc;
    }
    if(!w[AVAILABLE])return 0x1f;
    if(kind==4){
        if(width!=32||size!=0x410||!valid(w+DEVICES,0,1))return 0x1f;
    }else if(kind==1){
        if(width!=48||size!=0x610||!valid(w+SOURCES,0,0))return 0x1f;
    }else if(kind==5){
        if(width!=80||size!=0xec0||!valid(w+POLICIES,0,0))return 0x1f;
    }else if(kind!=2||width!=64||size!=0x630)return 0x1f;
    B*cpu=0;
    U rc=pmu_acquire391(g,p,&cpu);
    if(rc)return rc;
    B*out=cpu+(kind==2?0x34e8:kind==4?0x2050:kind==1?0x1a40:0x2670);
    rc=format(g,w,out,kind,size);
    if(!rc)rc=send(g,p,out,kind);
    if(!rc)mark(w,kind);
    pmu_release391(g,p);
    return rc;
}
