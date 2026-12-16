#include "commands391.h"
typedef U (*Solver)(B*,B*,B*,U*);
extern U initial_plan391(B*,B*,B*,U*);
extern U read_mask391(B*,B,U*);

/* Preserve the host's first pass. Recompute only the nested PLL marked
   for a second pass, using the requested parent frequency. The 32-bit
   product on the final integer path is deliberate. */
U memory_plan391(B*g,B*mem,B*plan,U*out){
    U rc=initial_plan391(g,mem,plan,out),freq;
    if(rc)return rc;
    B*pll=P(plan,0x78);
    if(!pll)return 0x1f;
    if(!(D(pll,0x1c)&0x400))return 0;
    U den=D(plan,0x3c),ratio=D(plan,0x38)*D(plan,0x40);
    if(plan[0x48]){
        den=(den<<13)+D(plan,0x4c)+0x1000;
        ratio<<=13;
    }
    if(!den)return 0x1f;
    D(pll,8)=(U)(((A)D(plan,8)*ratio)/den);
    rc=((Solver)P(mem,0x630))(g,mem,pll,&freq);
    if(rc)return rc;
    den=D(plan,0x38)*D(plan,0x40);
    ratio=D(plan,0x3c);
    if(!den)return 0x1f;
    if(plan[0x48]){
        ratio=(ratio<<13)+D(plan,0x4c)+0x1000;
        den<<=13;
        if(!den)return 0x1f;
        *out=(U)(((A)freq*ratio)/den);
    }else *out=(freq*ratio)/den;
    return 0;
}

/* The two known plans contain a redundant type 5 row. Preserve every
   other XP type number. An already executing plan must be left alone. */
void compact_plan391(B*g,B*perf){
    if(!late(g)||!perf||P(g,0x1e80)!=perf||D(perf,0x243a8)!=1||
       D(perf,0x2457c)||perf[0xae1]||!perf[0xae2])return;
    static const B short_plan[]={5,7,6,4,14,15};
    static const B long_plan[]={3,17,5,7,6,4,14,15,18};
    U n=D(perf,0x24578);
    if(n!=6&&n!=9)return;
    B*p=perf+0x243b0;
    for(U i=0;i<n;i++){
        B*r=p+24*i;
        if(D(r,0)!=(n==6?short_plan[i]:long_plan[i]))return;
        for(U j=4;j<24;j++)if(r[j])return;
    }
    for(U i=n==6?0:2;i+1<n;i++)copy391(p+24*i,p+24*(i+1),24);
    zero391(p+24*(n-1),24);
    D(perf,0x24578)=n-1;
}
typedef U (*Control)(B*,B*,B);
typedef U (*Clock)(B*,B*,B*);
static U control(B*g,B*c,B enable,B selector){
    if(!late(g))return ((Control)P(c,0x4d0))(g,c,enable);
    if(!c||P(g,0x1e70)!=c||enable>1)return 0x1f;
    B*p=P(g,0x1ef0);
    if(!p||(int)D(p,0xa70)<3||!p[0x85c]||!c[0x4cbc]||c[0x4cd1]==255)return 0;
    B*set=c+0x4ed4;
    if(set[1]>1)return 0x1f;
    U mask=0;
    U rc=read_mask391(set,*set,&mask);
    if(rc)return rc;
    /* Native XP64 clock command includes a trailing eight-byte pointer. */
    B cmd[0xf8]={0};
    cmd[0]=2;cmd[4]=3;cmd[8]=enable?2:0;
    D(cmd,12)=mask;cmd[16]=selector;cmd[17]=0xa1;
    rc=((Clock)P(c,0x4c0))(g,c,cmd);
    return rc?rc:cmd[2]?0:0xffff;
}
U clock_transition391(B*g,B*c,B enable){return control(g,c,enable,4);}
U clock_event391(B*g,B*c,B enable){return control(g,c,enable,0);}
