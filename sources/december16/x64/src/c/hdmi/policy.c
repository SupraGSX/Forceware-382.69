/* November 9 XP HDMI admission, including the legacy rate defaults,
 * GP108, native SOR capability and per-connector passive adapter limits.
 * RM rates are in kHz. The Windows display record counts 10 kHz units. */
#include "../audio/edid-blocks.h"
#define W(p,o) (*(U*)((B*)(p)+(o)))
#define P(p,o) (*(B**)((B*)(p)+(o)))
#define MARK 0xa0000000U
#define MAX_RATE 594000U
extern U readCaps(B*,B*,struct Caps*);
extern U nativeHdmi(B*);
extern U legacyQuery(U,U,void*,U);
extern U rmControl(U,U,U,void*,U);
extern U adapter_hz(B*);
typedef B *(*GetSor)(B*,U);

static U min(U a,U b){return a<b?a:b;}
static U legacyDefault(U kHz){return kHz==165000||kHz==225000||kHz==297000;}
U sourceModern(U arch,U impl){
    return (arch==0x120 && (impl==0||impl==4||impl==6)) ||
           (arch==0x130 && (impl==2||impl==4||impl==6||impl==7||impl==8));
}
U legacySource(U arch,U impl){
    static const U table[][2]={
        {192,0},{192,1},{192,3},{192,4},{192,8},{192,14},{192,15},
        {208,9},{224,4},{224,6},{224,7},{240,0},{240,1},{256,6},
        {256,8},{272,7},{272,8}
    };
    for(U i=0;i<sizeof(table)/sizeof(table[0]);i++)
        if(table[i][0]==arch&&table[i][1]==impl)return 1;
    return 0;
}

U bridge(B *adapter,B *display){
    U mask=W(display,0),type=W(display,0x2cf8),proto=W(display,0x2cfc);
    if(!mask||(mask&(mask-1))||!(mask&0xffffff00)||type!=2||
        (proto!=1&&proto!=2&&proto!=5))return 0;
    U arch=W(adapter,0xcf8),impl=W(adapter,0xcfc);
    U legacy=legacySource(arch,impl);
    struct Caps c;
    readCaps(adapter,display,&c);
    U positive=c.status==GOOD&&!c.conflict&&c.legacy&&(display[0x44]&128)&&
               (W(display,0x2ce0)&32)&&nativeHdmi(display);
    U caps=positive&&!legacy?c.scdc:0;
    U rate=0;
    if(legacy||sourceModern(arch,impl)){
        U q[2]={mask,0},stock=0;
        if(!legacyQuery(W(adapter,0x3c),0x151,q,8)&&q[1]&&q[1]<=60000){
            stock=q[1];
            U flags=W(display,0x2ce0);
            if(!(flags&3)){
                U scale=(flags&4)?2:1,board=W(adapter,0x1014);
                if(board<=60000/scale && board*scale>stock)stock=board*scale;
            }
            W(display,0x18)=stock;
        }else W(display,0x18)=min(W(display,0x18),16500);
        if(positive){
            U max=legacy?340000:MAX_RATE;
            U sink=min(c.tmds,max);
            W(display,0x18)=min(W(display,0x18),min(16500,sink/10));
            if(stock){
                U standard=legacy?legacyDefault(stock*10):stock==16500;
                rate=min(sink,standard?max:stock*10);
            }
        }
        caps|=MARK|(rate<<3);
    }
    U p[3]={W(adapter,0x15b0),mask,caps};
    U ok=rmControl(W(adapter,0xc38),W(adapter,0xc64),0x730293,p,12);
    if(ok&&rate){
        U q[5]={W(adapter,0x15b0),mask,0,0,0};
        if(rmControl(W(adapter,0xc38),W(adapter,0xc64),0x73028a,q,20)
           &&q[2]>=25000&&(!legacy||q[2]<=600000))
            W(display,0x18)=min(rate,q[2])/10;
    }
    return ok;
}

U applyClock(B *gpu,B *common,B *tmds,U packed){
    if((packed&0xff800000U)!=MARK)return 0;
    U arch=W(gpu,0xcb0),impl=W(gpu,0xcac),legacy=legacySource(arch,impl);
    if(legacy?(packed&7):!sourceModern(arch,impl))return 0;
    if(!tmds[0x101a])return 0;
    U rate=(packed>>3)&0xfffffU;
    if(rate>(legacy?340000:MAX_RATE)||(rate&&rate<25000))return 0;
    B *resource=P(common,0x678);
    if(!resource||W(resource,0x9c)!=2)return 0;
    U original=W(resource,0x98);
    if(!original)return 0;
    U bound=original;
    if(rate){
        U standard=legacy?legacyDefault(original):original==165000;
        U admitted=min(rate,standard?(legacy?340000:MAX_RATE):original);
        if(admitted>340000&&(packed&5)!=5)admitted=340000;
        bound=min(admitted,original);
        B *disp=P(gpu,0x1e38);
        if(disp){
            U index=W(resource,0x94),count=W(disp,0x1800);
            GetSor get=(GetSor)P(disp,0x200);
            if(get&&count&&count<=4&&index<count&&index==W(common,0x680)){
                B *sor=get(disp,index);
                if(sor&&P(sor,0xb0)==resource){
                    U hz=W(sor,0x3c8);
                    if(hz>=10000000U&&hz<=2550000000U&&hz%10000000U==0)
                        bound=min(admitted,hz/1000);
                }
            }
        }
        U hz=adapter_hz(common);
        if(hz)bound=min(bound,hz/1000);
    }
    W(common,0x730)=bound;
    return bound;
}
