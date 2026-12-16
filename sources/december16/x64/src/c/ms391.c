#include "pg391.h"
#include "bios391.h"
static const B *metadata(B*b,U*selector){
    if(!b)return 0;
    U header=D(b,0x9f0),control=D(b,0x9fc);
    const B*h=bios_span(b,header,7),*c=bios_span(b,control,4);
    if(!h||!c||h[0]!=0x10||h[1]<7||(h[2]!=8&&h[2]!=9)||h[3]>=6||
       c[1]<4||!bios_span(b,control,c[1])||!bios_span(b,header,h[1]+h[2]*h[3]))return 0;
    U s=0;
    if(c[0]==0x30){
        if(c[1]<9||(s=c[8])>2)return 0;
    }else if(c[0]!=0x10&&c[0]!=0x20)return 0;
    if(s){
        if(h[2]!=9)return 0;
        for(U i=0;i<h[3];i++){
            const B*r=h+h[1]+i*h[2];
            if((r[0]&17)==17&&(r[8]&~((1u<<(s+1))-1)))return 0;
        }
    }
    *selector=s;
    return h;
}
int gp107_ms(B*g){
    if(!g||D(g,0xcb0)!=0x130||D(g,0xcac)!=7||!late(g))return 0;
    B*pg=pg_of(g),*e=ms_engine(pg);
    U selector;
    return controller(pg)&&e&&D(e,0x188)==4&&metadata(bios_of(g),&selector)&&!selector;
}
static U row_mask(U flags,U selector,U src){
    if(!(flags&16))return 0;
    if(!selector)return 1;
    return (src&1)|(selector==1?(src&2)<<2:(src&6)<<1);
}
void ms_row391(B*row,B*b,U i,U flags){
    if(i>=6)return;
    B*e=extended(row-0x688-16*i);
    if(!e)return;
    U sel;
    const B*h=metadata(b,&sel);
    if(!h||i>=h[3]){
        D(e,READY)=0;
        return;
    }
    const B*r=h+h[1]+i*h[2];
    U src=h[2]==9?r[8]:0;
    if((flags&17)==17&&sel&&(src&~((1u<<(sel+1))-1))){
        D(e,READY)=0;
        return;
    }
    if(flags&1)D(e,ROWS+4*i)=row_mask(flags,sel,src);
    D(e,READY)=1;
}
void ms_parsed391(B*end,B*b,U count){
    if(count>6)return;
    B*e=extended(count?end-0x688-16*count:end);
    if(!e)return;
    U sel;
    D(e,READY)=metadata(b,&sel)!=0;
    D(e,VALID)=0;
}
static U snapshot(B*pg,B*e){
    if(!D(e,VALID)){
        U mask=0;
        if(!pg[0x764])for(U i=0;i<6;i++)if(pg[0x684+16*i])mask|=D(e,ROWS+4*i);
        D(e,UNION)=mask;
        D(e,VALID)=1;
    }
    return D(e,UNION);
}
static B*selected(B*g,B*pg){
    if(!gp108_ms(g)||pg!=pg_of(g)||!controller(pg))return 0;
    B*e=extended(pg);
    return e&&D(e,READY)?e:0;
}
void ms_filter391(B*g,B*pg,B clock){
    B*e=selected(g,pg);
    if(!e||!clock||!(snapshot(pg,e)&8))return;
    B*perf=P(g,0x1e80);
    if(!perf)return;
    U cur=D(perf,0x21110);
    PgIndex index=(PgIndex)P(pg,0x2a8);
    if(!index||cur>=D(perf,0x21108)||cur>=16)return;
    U i=(B)index(g,pg,cur);
    if(i<6)D(e,ROWS+4*i)&=~8u;
}
void ms_word391(B*g,B*pg,B i,U*value){
    if(i>=6||!pg||pg!=pg_of(g)||!value||*value>255)return;
    if(!gp107_ms(g)&&!gp108_ms(g))return;
    if(!controller(pg))return;
    B*e=selected(g,pg);
    if(e){
        U mask=D(e,ROWS+4*i);
        if(!(mask&~13u)){
            snapshot(pg,e);
            *value|=HOST_TAG|(mask<<8);
            return;
        }
    }
    /* Baseline map for selectors without a live controller 3. */
    U sel,mask=1;
    const B*h=metadata(bios_of(g),&sel);
    if(!h)return;
    if(sel){
        if(i>=h[3])return;
        for(U j=0;j<h[3];j++){
            const B*r=h+h[1]+j*h[2];
            if((r[0]&17)==17&&(r[8]&(1u<<sel)))return;
        }
        const B*r=h+h[1]+i*h[2];
        if((r[0]&17)!=17)return;
        mask=row_mask(r[0],sel,r[8]);
    }else if(i<h[3]&&(h[h[1]+i*h[2]]&17)==1)mask=0;
    *value|=HOST_TAG|(mask<<8);
}
U ms_latency391(B*g,B*pg,B clock){
    if(!pg||pg!=pg_of(g))return 0;
    B*e=selected(g,pg);
    if(!e&&!gp107_ms(g))return 0;
    U mask=e?snapshot(pg,e):0;
    B*di=P(pg,0x7b8);
    U t=125+(clock?90:0)+((di&&(D(di,0x8c)&2))?40:0);
    if(!clock&&(mask&8)){
        PgIndex index=(PgIndex)P(pg,0x2a8);
        if(!index)return 0x80000000u;
        U i=(B)index(g,pg,0);
        if(i>=6)return 0x80000000u;
        if(D(e,ROWS+4*i)&8)t+=80;
    }
    return t;
}

U ms_ready391(B*g,B*pg){return gp107_ms(g)||selected(g,pg)!=0;}
