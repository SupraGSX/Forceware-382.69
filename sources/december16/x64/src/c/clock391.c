#include "board391.h"
#include "bios391.h"

/* SET only. Object offsets below refer to native XP AMD64 groups.
   The old payload and the new PMU surface are both byte-packed. */
static int cleared(const B*s,U n){
    for(U i=0;i<n;i++)if(s[i])return 0;
    return 1;
}
static U ordinal(U v){
    switch(v){
    case 5:case 7:return v;
    case 17:return 13;
    case 19:case 20:case 21:case 24:case 25:case 31:return v-5;
    default:return 255;
    }
}
static U domain(U v){
    switch(v){
    case 0x10:case 0x40:return v;
    case 0x10000:case 0x40000:case 0x80000:case 0x100000:
    case 0x800000:case 0x1000000:case 0x2000000:return v>>4;
    default:return 0;
    }
}
static U domains(B*c,B*h,const B*s,B*d){
    U mask=D(h,0),mapped=0,programmable=0;
    if(h!=c+0x27c0||!P(h,8)||s[20]>1||!cleared(s+22,26)||D(s,4)!=mask)return 0x1f;
    for(U i=0;i<32;i++){
        if(D(s,8)&(1u<<i)){
            U n=ordinal(i);
            if(n==255)return 0x1f;
            mapped|=1u<<n;
        }
        if(!(mask&(1u<<i)))continue;
        const B*r=s+48+i*64;
        B*o=object391(h,i);
        if(!o||*r!=*o||ordinal(D(r,4))==255||!domain(D(r,8)))return 0x1f;
        if(*r==2){
            if(!cleared(r+22,42))return 0x1f;
        }else{
            if((*r!=4&&*r!=5)||!cleared(r+24,4)||!cleared(r+36,20)||
               !cleared(r+(*r==4?60:57),*r==4?4:7))return 0x1f;
            programmable|=1u<<i;
        }
    }
    zero391(d,0xa40);copy391(d,s,8);
    D(d,8)=mapped;D(d,12)=programmable;D(d,16)=D(s,12);
    W(d,20)=W(s,16);d[22]=c[0x29d9];copy391(d+23,s+18,3);
    d[26]=1;d[27]=s[21];copy391(d+28,s+24,20);
    for(U i=0;i<32;i++)if(mask&(1u<<i)){
        const B*r=s+48+64*i;
        B*q=d+64+80*i;
        copy391(q,r,*r==2?56:24);
        if(*r!=2)copy391(q+32,r+28,8);
        if(*r==4)D(q,68)=D(r,56);
        if(*r==5)q[65]=r[56];
        D(q,4)=ordinal(D(r,4));D(q,8)=domain(D(r,8));
    }
    return 0;
}
static U programs(B*b,B*c,B*h,const B*s,B*d){
    if(h!=c+0x2e60||!b||!P(h,8))return 0x1f;
    U off=D(b,0x904);
    const B*t=bios_span(b,off,8);
    if(!t)return 0x1f;
    U slaves=t[5],vf=t[7],stride=t[2]+t[4]*slaves+t[6]*vf;
    if((t[0]&0xf0)!=0x10||t[1]<8||t[2]<5||!t[3]||t[4]<3||t[6]<2||
       slaves>6||vf>3||h[0x928]!=slaves||h[0x929]!=vf||s[36]!=slaves||s[37]!=vf||
       !bios_span(b,off,t[1]+stride*t[3]))return 0x1f;
    B*ctx=P(c,0x4cb0);
    if(!ctx||!D(ctx,0x65c))return 0x1f;
    A ref=D(ctx,0x65c);
    for(U i=0;i<255;i++)if(active391(s,i)){
        B*o=object391(h,i);
        if(!o||i>=t[3])return 0x1f;
        const B*r=s+48+80*i,*entry=t+t[1]+stride*i;
        if((*o!=0&&*o!=2&&*o!=3)||*r!=*o||r[1]!=o[0x40]||o[0x40]>2||
           (entry[0]&15)!=(*o==2?0:*o==3?1:2)||((entry[0]>>4)&7)!=o[0x40])return 0x1f;
        if(*o&&(!cleared(r+24,20)||(o[0x40]==2&&(t[2]<13||((ref*D(entry,9))>>12)>=65535))))return 0x1f;
    }
    zero391(d,0x5fd0);copy391(d,s,48);
    for(U i=0;i<255;i++)if(active391(s,i)){
        const B*r=s+48+80*i,*entry=t+t[1]+stride*i;
        B*q=d+48+96*i;
        q[0]=*r?*r+1:0;q[2]=r[1];D(q,4)=D(r,2);
        if(!*r)continue;
        q[8]=r[6];copy391(q+9,r+7,vf*4);
        if(r[1]==2){
            D(q,52)=D(entry,5);D(q,56)=D(entry,9);D(q,60)=(U)((ref*D(entry,9))>>12);
        }
        if(*r==2)copy391(q+64,r+44,slaves*2);
        else for(U j=0;j<slaves;j++){
            q[64+4*j]=r[44+4*j];W(q,66+4*j)=W(r,46+4*j);
        }
    }
    return 0;
}
static U calibration(B*c,B*h,const B*s,B*d){
    if(P(c,0x4cb0)!=h||D(h,0)!=D(s,4))return 0x1f;
    for(U i=0;i<32;i++)if(active391(s,i)){
        const B*r=s+16+i*16;
        if(*r!=1||r[2]>1||!D(r,4)||!D(r,8))return 0x1f;
    }
    zero391(d,0x410);copy391(d,s,16);
    for(U i=0;i<32;i++)if(active391(s,i)){
        const B*r=s+16+i*16;
        B*q=d+16+i*32;
        q[0]=*r;q[2]=r[1];D(q,4)=D(r,12);copy391(q+8,r+4,8);
    }
    return 0;
}
/* Read the native oscillator configuration after validating every ROM row. */
static U oscillator(U id){
    if(id==0)return 0x136e14;
    if(id==2)return 0x136414;
    if(id>=3&&id<=8)return 0x1e0214+(id-3)*0x400;
    if(id==9)return 0x132a14;
    return 0;
}
typedef U (*ReadReg)(B*,U,U,U);
static U fll(B*g,B*c,B*h,const B*s,B*d){
    B*ctx=P(c,0x4cb0),*b=bios_of(g);
    ReadReg read=(ReadReg)P(g,0x3b8);
    if(!ctx||h!=ctx+0x438||D(h,0)!=D(s,4)||!P(h,8)||!b||!read)return 0x1f;
    U off=D(b,0x908);
    const B*t=bios_span(b,off,4);
    if(!t||t[0]!=0x10||t[1]<4||t[2]<15||!t[3]||t[3]>32||!bios_span(b,off,t[1]+t[2]*t[3]))return 0x1f;
    B flags[32],hw[32];
    for(U i=0;i<32;i++)if(active391(s,i)){
        if(i>=t[3])return 0x1f;
        const B*r=s+32+32*i,*e=t+t[1]+i*t[2];
        B*o=object391(h,i);
        if(!o||*o!=1||*r!=1||*e!=1||e[2]!=o[0x40]||r[1]!=o[0x40]||
           (e[7]&31)!=o[0x41]||W(e,11)!=W(o,0x42)||!domain(D(r,8))||
           !oscillator(o[0x40])||D(r,28))return 0x1f;
        flags[i]=(e[7]>>5)&1;
    }
    for(U i=0;i<32;i++)if(active391(s,i)){
        U v=read(g,0,0,oscillator(object391(h,i)[0x40]));
        if(v==0xffffffffu||v==0xbadf1100u)return 0x1f;
        hw[i]=(v&6)==2;
    }
    zero391(d,0x420);copy391(d,s,32);
    for(U i=0;i<32;i++)if(active391(s,i)){
        const B*r=s+32+32*i;
        B*q=d+32+32*i;
        q[0]=1;copy391(q+2,r+1,5);W(q,8)=W(r,6);
        D(q,12)=domain(D(r,8));copy391(q+16,r+12,10);
        q[26]=flags[i];q[27]=hw[i];D(q,28)=D(r,24);
    }
    return 0;
}
static U vf_points(B*c,B*h,const B*s,B*d){
    if(h!=c+0x3790)return 0x1f;
    for(U i=0;i<255;i++)if(active391(s,i)){
        const B*r=s+48+16*i;
        if(*r>1||W(r,2)||(!*r&&(W(r,6)||D(r,12)))||(*r&&W(r,10)))return 0x1f;
    }
    zero391(d,0x1020);copy391(d,s,48);
    for(U i=0;i<255;i++)if(active391(s,i)){
        const B*r=s+48+16*i;
        B*q=d+48+16*i;
        q[0]=*r+1;q[2]=r[1];
        /* Shipped 11-9 uses a typed frequency delta for voltage points.
           Type zero at +8, signed kHz at +12. */
        if(*r){D(q,4)=D(r,4);D(q,12)=D(r,12);}
        else{W(q,4)=W(r,4);D(q,8)=D(r,8);}
    }
    return 0;
}
static U controllers(B*c,B*h,const B*s,B*d){
    if(h!=c+0x4cb8||D(h,0)!=D(s,4)||!cleared(s+13,3))return 0x1f;
    for(U i=0;i<32;i++)if(active391(s,i)){
        const B*r=s+16+48*i;
        if(*r!=1||r[3]||!domain(D(r,4))||!cleared(r+38,10))return 0x1f;
    }
    zero391(d,0x810);copy391(d,s,13);
    for(U i=0;i<32;i++)if(active391(s,i)){
        const B*r=s+16+48*i;
        B*q=d+16+64*i;
        q[0]=1;W(q,2)=W(r,1);D(q,8)=domain(D(r,4));copy391(q+12,r+8,30);
        q[42]=q[46]=255;
    }
    return 0;
}
U clock_table391(B*g,B*h,const B*s,B*d){
    B*c=P(g,0x1e70);
    U k=h[33],large=k==1||k==4;
    if(!c||h[24]!=(large?255:32)||*s!=(large?2:1)||(large&&(s[35]&128)))return 0x1f;
    switch(k){
    case 0:return domains(c,h,s,d);
    case 1:return programs(bios_of(g),c,h,s,d);
    case 2:return calibration(c,h,s,d);
    case 3:return fll(g,c,h,s,d);
    case 4:return vf_points(c,h,s,d);
    case 5:return controllers(c,h,s,d);
    default:return 0x1f;
    }
}
U states391(B*g,B*h,const B*s,B*d){
    B*owner=P(g,0x1e80);
    if(!owner||h!=owner+0x22008||h[24]!=255||h[42]!=48||h[43]!=208||
       *s!=2||(s[35]&128)||!P(h,8)||D(h,0)!=D(s,4))return 0x1f;
    U count=D(owner,0x23260);
    if(count>32||count!=D(s,44))return 0x1f;
    for(U i=0;i<255;i++){
        if(!!object391(h,i)!=active391(s,i))return 0x1f;
        if(!active391(s,i))continue;
        const B*r=s+48+i*208;
        if(*r!=3||r[1]>2||W(r,2)||!cleared(r+8+count*6,200-count*6))return 0x1f;
    }
    zero391(d,0x10f30);copy391(d,s,43);
    d[43]=d[44]=255;d[45]=s[43];D(d,48)=count;
    for(U i=0;i<255;i++)if(active391(s,i)){
        const B*r=s+48+i*208;
        B*q=d+64+i*272;
        q[0]=3;q[2]=r[1];D(q,4)=D(r,4);
        for(U j=0;j<count;j++){
            copy391(q+8+8*j,r+8+6*j,6);
            W(q,14+8*j)=W(r,8+6*j);
        }
    }
    return 0;
}
