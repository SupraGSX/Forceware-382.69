#include "fw391.h"
typedef U (*FinalWrite)(B*,B*,U,B*,U,B);
/* This is a second write, after the WPR construction. Leave the native
 * staging area untouched. Its lifetime ends immediately after the call. */
static int descriptor(B*f,B*s){
    if(D(f,0x4d0)==7 && D(f,0x3f0)==0x87000)
        return D(s,24)==0x3e00 && D(s,20)==0x27f8 && D(s,36)==0x5b7c;
    if(D(f,0x4d0)==1 && D(f,0x3f0)==0x627000){
        B*h=P(f,0x370);
        return h && D(h,0)==0x290 && D(h,8)==2 && D(h,12)==0x01698d1a &&
           D(h,0x5c)==0x2800 && !D(h,0x6c) && !D(h,0x74) &&
           D(h,0x78)==0x1d18 && D(h,0x80)==0x2914 &&
           !D(s,4) && !D(s,24) && D(s,20)==0x1d18 && D(s,36)==0x2914;
    }
    return 0;
}
U final_write(B*g,B*f,U offset,B*s,U n,B port){
    U v[21]={0};
    FinalWrite write=(FinalWrite)P(f,0x278);
    if(!offset&&n==56&&!port&&s&&late(g)&&descriptor(f,s)){
        v[8]=D(s,4); v[9]=D(s,8); v[10]=D(s,12);
        v[11]=v[15]=D(s,24); v[12]=D(s,20);
        v[16]=D(s,28); v[17]=D(s,32); v[18]=D(s,36);
        v[19]=D(s,48); v[20]=D(s,52);
        return write(g,f,offset,(B*)v,84,port);
    }
    return write(g,f,offset,s,n,port);
}
/* Read using XP's existing ring callbacks and commit pointer, with enough
 * stack for every representable packet length. No acknowledge is synthesized. */
extern U pmu_reader(B*,B*,B*);
extern void pmu_report(U,U);
U pmu_init391(B*g,B*p,B*out,const H*status){
    B packet[256]={0};
    U r=pmu_reader(g,p,packet);
    if(r){pmu_report(0,1);return r;}
    if(packet[0]!=7 || packet[1]!=52 || packet[4])return 0x40;
    if(status[packet[5]])return status[packet[5]];
    for(U i=0;i<5;i++)out[i]=packet[i];
    out[1]=48;
    for(U i=5;i<10;i++)out[i]=packet[i+1];
    for(U i=10;i<28;i++)out[i]=packet[i+2];
    for(U i=28;i<48;i++)out[i]=packet[i+4];
    return 0;
}
