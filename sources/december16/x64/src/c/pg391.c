#include "pg391.h"
#include "rpc391.h"
extern U pg_stock(B**,B*);
extern B *pg_alloc(U);
extern void pg_free(B*);
extern void pg_clear(B*,U,A);
extern void pg_init(B*,B*);
extern B *pg_cast(B*,B*);
extern void pg_class(void),pg_parent_class(void),pg_old_method(void);
extern void pg_ctor(B*);
extern U pg_finish(B*);
typedef void (*Bind)(B*,B*);

U pg_factory391(B**out,B*parent,B*g){
    if(!g||D(g,0xcb0)!=0x130||D(g,0xcac)-7>1)return pg_stock(out,parent);
    U is108=D(g,0xcac)==8, length=is108?0x298:0x268;
    B*e=pg_alloc(length);
    if(!e)return 0x51;
    pg_clear(e,0,length);
    pg_init(e,(B*)pg_class);
    B*base=pg_cast(parent,(B*)pg_parent_class);
    if(parent){
        if(!base||!(base=P(base,8))||!P(base,16)){
            pg_clear(e,0,length);
            pg_free(e);
            return 0x1f;
        }
        ((Bind)P(base,16))(base,e+8);
    }
    pg_ctor(e);
    U status=pg_finish(e+8);
    if(status){
        pg_clear(e,0,length);
        pg_free(e);
        return status;
    }
    if(is108){
        for(U i=0;i<6;i++)D(e,ROWS+4*i)=1;
        D(e,OWNER)=OWNER_TAG;
        if(P(e,0x178)==(B*)pg_old_method)P(e,0x178)=(B*)pg_marker391;
    }
    *out=e;
    return 0;
}
static int flags_ok(U flags){
    return flags==5||flags==6||flags==9||flags==10;
}
static int engine_ok(B*e){
    return e&&D(e,0x188)==4&&D(e,0x1b8)<=0x3fff&&
        (!D(e,STATE)||D(e,STATE)==MASK_TAG);
}
U pg_update391(B*g,B*pg,U pst,B reset){
    if(reset||!late(g))return 0;
    if(!pg||pg_of(g)!=pg||pst>=16)return 0x1f;
    B*e=ms_engine(pg);
    U f=D(pg,0x7cc);
    PgIndex get=(PgIndex)P(pg,0x2a8);
    PgSend send=(PgSend)P(pg,0x1c0);
    if(!engine_ok(e)||!flags_ok(f)||!get||!send)return 0x1f;
    U i=(B)get(g,pg,pst);
    if(i>=6)return 0x1f;
    U policy=D(pg,0x688+16*i);
    if(policy!=0xffffffffu&&policy>0x3fff)return 0x1f;
    D(e,POLICY)=policy;
    D(e,STATE)=MASK_TAG;
    B request[40]={0};
    W(request,2)=4;
    D(request,8)=f;
    D(e,COUNT)++;
    U result=send(g,pg,request,1);
    D(e,LAST)=result;
    return result;
}
static U convert(B*g,B*c){
    if(!c)return 0x1f;
    U op=W(c,6);
    if(op!=3&&op!=4)return 0;
    if(W(c,0)!=0x2803||W(c,4)!=6)return 0x1f;
    for(U i=op==3?20:16;i<40;i++)if(c[i])return 0x1f;
    int mapped=gp108_ms(g)||gp107_ms(g);
    if(op==3){
        U reset=D(c,8),raw=D(c,12),policy=0;
        if(reset>1)return 0x1f;
        if(mapped&&(raw&0xffff0000u)==HOST_TAG){
            policy=(raw>>8)&255;
            if(reset||(policy&~13u))return 0x1f;
        }else if(raw>(mapped?255:1))return 0x1f;
        if(reset&&raw)return 0x1f;
        c[8]=(B)raw!=0;
        c[10]=policy;
        D(c,12)=reset?0xffffffffu:D(c,16);
        D(c,16)=0;
        return 0;
    }
    U flags=D(c,12);
    if(D(c,8)||!flags_ok(flags))return 0x1f;
    B*e=ms_engine(pg_of(g));
    if(!engine_ok(e))return 0x1f;
    /* November 9 suppresses RPPG_CTRL_MS on both chips. Bit 14
       additionally depends on the BIOS row and the live clock test. */
    U mask=D(e,0x1b8)&~0x100u;
    if(mapped)mask|=0x4000;
    if(D(e,STATE)==MASK_TAG){
        U policy=D(e,POLICY);
        if(mapped&&(policy&2))policy|=0x4000;
        mask&=policy;
    }
    if(!(flags&8))mask&=~0x4000u;
    if(!(flags&2))mask&=~2u;
    if(!(mask&2))mask&=~0x4001u;
    if(!(mask&4))mask&=~0x1008u;
    W(c,6)=8;
    D(c,8)=4;
    D(c,12)=mask;
    return 0;
}

#define PG_PARAMS B*g,B*p,B*c,B*r,Transfer391*d,U queue,Done391 cb,B*arg,U*seq,B*timer
U pg_submit391(PG_PARAMS){
    if(late(g)&&convert(g,c))return 0x1f;
    return native_submit(p)(g,p,c,r,d,queue,cb,arg,seq,timer);
}
/* 11-1 replaces the earlier 391 adaptive-PG interpretation of unit 14.
 * The 10/20 table describes one legacy NVVDD rail. The current selector
 * is independent of the rail ID. */
typedef U (*PsiTable)(B*,U*);
typedef U (*PsiRead)(B*,U*,U,U,const char*);
typedef B (*Rail)(B*,B*,U);
static U psi_start(B*g,B*c,U*split){
    U controllers=D(c,24),address=0,version=0;
    if(controllers&~7u)return 0x1f;
    if(!controllers)return 0;
    B*b=P(g,0x1ea8),*v=P(g,0x1eb8);
    if(!b||!v||!P(b,0x3a0)||!P(b,0x1d8)||!P(v,0x228))return 0x1f;
    U s=((PsiTable)P(b,0x3a0))(b,&address);
    if(s)return s;
    if(!address)return 0x56;
    const char format[3]={'1','b',0};
    s=((PsiRead)P(b,0x1d8))(b,&version,address,0,format);
    if(s)return s;
    if(version!=0x10&&version!=0x20)return 0x40;
    B logic=((Rail)P(v,0x228))(g,v,1);
    B sram=((Rail)P(v,0x228))(g,v,2);
    *split=logic!=255&&sram!=255;
    return 0;
}
U psi_submit391(PG_PARAMS){
    Submit391 send=native_submit(p);
    if(!late(g))return send(g,p,c,r,d,queue,cb,arg,seq,timer);
    if(!send||!c||r||d||queue||arg||!seq||!timer||
       W(c,0)!=0x2003||W(c,4)!=14||W(c,6)>3)return 0x1f;
    B wire[16]={3,16,0,0,14,0,0,0};
    U split=0;
    if(!c[6]){
        if(cb)return 0x1f;
        U rc=psi_start(g,c,&split);
        if(rc)return rc;
        D(wire,8)=D(c,16);
        D(wire,12)=D(c,20);
    }else if(c[6]==1){
        U legacy=!c[8]?200000:c[8]==1?20:30;
        if(!cb||c[8]>2||D(c,12)!=legacy)return 0x1f;
        wire[6]=2; wire[8]=c[8]; wire[9]=1;
    }else{
        if(cb)return 0x1f;
        wire[6]=c[6]+1;
        if(c[6]==2){
            if(c[8]>1)return 0x1f;
            wire[9]=c[8];
            D(wire,12)=D(c,12);
        }else wire[8]=c[8];
    }
    U status=send(g,p,wire,r,d,queue,cb,arg,seq,timer);
    if(status||c[6]||!D(c,24))return status;
    wire[6]=1; wire[8]=0; wire[9]=c[8]; wire[10]=c[9]; wire[11]=c[10];
    W(wire,12)=W(c,12); W(wire,14)=split?W(c,14):0;
    return send(g,p,wire,r,d,queue,cb,arg,seq,timer);
}
