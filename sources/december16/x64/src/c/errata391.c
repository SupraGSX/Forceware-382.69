#include "bios391.h"
#define PROJECT(b) D(b,0xd5a)
#define SKU(b) D(b,0xd5f)
#define BUILD(b) D(b,0x94c)
#define CHIP(b) D(b,0xd50)
static int gp107(B*g){return g&&D(g,0xcb0)==0x130&&D(g,0xcac)==7;}
static int board210(B*b){
    return b&&PROJECT(b)==0x30313247&&(SKU(b)==0x30303030||SKU(b)==0x31303030);
}
/* Only tag a completed policy INFO record. Byte 0x25 and the three bytes
 * immediately before the 0x4c-stride array are XP output padding. */
U info391(B*g,B*out,U status){
    if(status||!out)return status;
    if(out[45]==0x47&&out[46]==0x31&&out[47]==7){
        out[37]=0;out[45]=out[46]=out[47]=0;
    }
    if(!gp107(g)||*out<0x30)return status;
    B*b=bios_of(g);
    out[37]=(board210(b)&&BUILD(b)<22556257)||
        (b&&PROJECT(b)==0x32313247&&BUILD(b)<22887195&&
        (SKU(b)==0x30303530||SKU(b)==0x31303530||SKU(b)==0x32303530));
    out[45]=0x47;out[46]=0x31;out[47]=7;
    return status;
}
extern U errata_native_bus(B*,B*,U);
extern U errata_native_states(B*,B*);
extern U errata_native_monitor(B*,B*,B*,B*);
extern U errata_native_parse(B*,B*,B*);
extern void errata_native_devinit(B*,B*);
extern void errata_native_memclock(B*,B*);
typedef U (*ReadRegister)(B*,U,U,U);
typedef void (*WriteRegister)(B*,U,U,U,U);
typedef B* (*ObjectAt)(B*,U);
static B*equation(B*h,U index){
    return h&&P(h,0x68)?((ObjectAt)P(h,0x68))(h,index):0;
}
/* The P400 timeout change is downstream of successful inherited setup. */
U bus391_p400(B*g,B*bus,U flags){
    U s=errata_native_bus(g,bus,flags);
    if(!s&&gp107(g)&&bus&&W(g,0xc62)==0x1cb3){
        U r=((ReadRegister)P(g,0x3b8))(g,0,0,0x1538);
        ((WriteRegister)P(g,0x380))(g,0,0,0x1538,(r&0xc0000000)|0xfff);
    }
    return s;
}
void devinit391(B*g,B*c){
    if(!gp107(g)||!c||P(g,0x1e70)!=c){errata_native_devinit(g,c);return;}
    if(!(((ReadRegister)P(g,0x3b8))(g,0,0,0x205e4)&1))errata_native_memclock(g,c);
}
U boost391(B*g,B*p){
    U s=errata_native_states(g,p);
    if(s||!gp107(g)||!p||P(g,0x1e80)!=p)return s;
    B*b=bios_of(g);
    if(((board210(b)&&BUILD(b)<21323487)||
       (b&&PROJECT(b)==0x34303932&&SKU(b)==0x31303030&&BUILD(b)<21343935))
       &&p[0x23277]<D(p,0x2325c))p[0x23277]=255;
    return s;
}
U monitor391(B*g,B*p,B*mon,B*rel){
    U s=errata_native_monitor(g,p,mon,rel);
    if(s||!gp107(g)||!p||P(g,0x1f98)!=p||mon!=p+0xf18||!(D(p,0xf20)&2))return s;
    B*b=bios_of(g);
    if(!board210(b)||BUILD(b)>=21260219)return s;
    B*o=equation(p+0xf20,1);
    if(o&&o[0]==9)D(o,0x74)=D(o,0x7c)=SKU(b)==0x31303030?31280:31455;
    return s;
}
#include "coefficients391.h"
U equations391(B*g,B*b,B*v){
    U s=errata_native_parse(g,b,v);
    if(s||!gp107(g)||!b||b!=bios_of(g))return s;
    B*p=P(g,0x1e80);
    if(!p||v!=p+0x6180)return s;
    int desktop=board210(b)&&BUILD(b)<21323487;
    int mobile=PROJECT(b)==0x34303932&&
       ((CHIP(b)==0x00353237&&BUILD(b)<21275766)||(CHIP(b)==0x00303537&&BUILD(b)<21275745));
    if(!desktop&&!mobile)return s;
    B*e=p+0x63a0;
    if(!v[4]||v[0x19]==255||!e[4]||e[0x19]==255)return s;
    return desktop?patch_dt(e):patch_nb(e);
}
/* The GP108 PERF constructor uses a fixed channel mask for flag 0x100.
 * Its XP object graph does not provide the stock optional mask helper. */
extern void xp_channel_log(U,U);
U channel391(B*g,B*p,U channel){
    U flags=D(P(p,0x26f18),(A)channel*28);
    if(flags&0x10)xp_channel_log(0,1);
    if(flags&0x20)xp_channel_log(0,1);
    if(flags&0x80)xp_channel_log(0,1);
    U value=((flags&0x400)?0x10:0)|((flags&0x40)?0x20:0)|((flags&0x100)?0x20000:0)|
        ((flags&2)?1:0)|((flags&0x200)?0x380000:0)|((flags&4)?0x80:0)|((flags&8)?0x20000000:0);
    if(value)((WriteRegister)P(g,0x380))(g,0,0,0x10a504+(channel<<4),value);
    return 0;
}
