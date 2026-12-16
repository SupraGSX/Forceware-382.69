/* XP x64 DFP owns the extra 16 bytes. Both allocation paths use the enlarged
 * size. The extension is cleared at rediscovery on both partner objects. */
typedef unsigned int U;
typedef unsigned char B;
#define W(p,o) (*(U*)((B*)(p)+(o)))
#define P(p,o) (*(B**)((B*)(p)+(o)))
#define KNOWN 0x44504d00U
typedef U (*F1)(B*);
typedef U (*F2)(B*,B*);
typedef U (*Timer)(B*,U,B*,U);
typedef U (*Acquire)(B*,U,U,B*);
typedef U (*Read)(B*,B*,U,B,U,U,B*);
extern U signature560(B*);
extern B *cast560(B*,B*);
extern B *metadata560(void);
static void clear(B*d){
    W(d,0x1ef0)=0;W(d,0x1ef4)=0;W(d,0x1ef8)=0;W(d,0x1efc)=0;
}

U probe560(B*g,B*d,B*out){
    if(!g||!d)return 0xffff;
    B *o=P(d,0x988), *io=P(g,0x1ec0);
    U port,status,kind=0;
    B buf[17],rate=0,timeout[32] __attribute__((aligned(8)));
    clear(d);
    if(!o||!io||((F1)P(o,0x348))(o))return 0xffff;
    port=((F1)P(o,0x110))(o);
    if(port>=15)return 0xffff;
    if(((F2)P(o,0x3f0))(g,o))return 0xffff;
    ((Timer)P(g,0x2b8))(g,100000,timeout,0);
    status=((Acquire)P(io,0x1c8))(io,port,1,timeout);
    if(status)return 0x63;
    ((F2)P(o,0x5a8))(o,g);
    buf[0]=0;
    Read read=(Read)P(io,0x4e8);
    status=read(g,io,port,0x80,0,17,buf);
    if(!status)status=signature560(buf);
    if(!status)kind=((buf[16]&0xf0)==0xa0)?2:1;
    if(!status&&kind==2){
        W(d,0x1ef0)=165000000;
        W(d,0x1ef4)=KNOWN|2;
        status=read(g,io,port,0x80,0x1d,1,&rate);
        W(d,0x1ef8)=status;
    }
    ((F2)P(o,0x5b0))(o,g);
    ((Acquire)P(io,0x1c8))(io,port,0,(B*)0);
    ((F2)P(o,0x3f8))(g,o);
    if(!status){
        W(d,0x1ef0)=kind==2?(rate?rate:120)*2500000U:165000000U;
        W(d,0x1ef4)=KNOWN|kind;
        if(out)*out=(B)kind;
    }
    return status;
}

U adapter_hz(B*o){
    if(!o||!P(o,0))return 0;
    B*d=cast560(o,metadata560());
    if(!d||P(d,0x988)!=o||W(d,0x1670))return 0;
    U state=W(d,0x1ef4),hz=W(d,0x1ef0);
    if(state==(KNOWN|1))return 165000000U;
    if(state==(KNOWN|2)){
        if(W(d,0x1ef8))return 165000000U;
        if(hz>=2500000U&&hz<=637500000U&&hz%2500000U==0)return hz;
        return 165000000U;
    }
    return 0;
}
U budget560(B*sor,B*o){
    U source=W(sor,0x3c8),a=adapter_hz(o);
    return a&&a<source?a:source;
}
