#include "board391.h"
/* Preserve the XP descriptor vtable, allocator and destructor. Append the
   base and bounded extent learned from the board's own read-only method. */
extern B*rom_base391(B*,B*,U,B*,U);
extern U rom_alloc391(B**,U);
extern void rom_free391(B*);
typedef U (*Reader)(B*,B*,B*,U,void*,H);
typedef U (*Base)(B*,B*,U*);
typedef U (*Reg)(B*,U,U,U);
enum { PREFIX=0x38,MARKER=0x38524f4d };
B*rom_factory391(B*g,B*image,U type,B*board,U offset){
    B*d=rom_base391(g,image,type,board,offset);
    if(!d||!late(g)||d[8]!=2)return d;
    B*b=P(d,0),*power=P(g,0x1f98),*out=0;
    U start=D(d,12),len=0;
    if(!b||start<16||!power||b[0x4e]||!P(b,0x58))goto done;
    if(((Reader)P(b,0x58))(g,power,b,start-6,&len,4))goto done;
    if(len<=16||start>0xffffffffu-(len-16))goto done;
    if(rom_alloc391(&out,0x48)||!out){out=0;goto done;}
    copy391(out,d,PREFIX);
    D(out,PREFIX)=start;D(out,PREFIX+4)=len-16;
    D(out,PREFIX+8)=MARKER;D(out,PREFIX+12)=0;
done:
    rom_free391(d);
    return out;
}
U rom_command391(B*g,B*svc,B*board,B op,U address,B*data,H length){
    if(op>1||!g||!svc||!board||P(g,0x1ec8)!=svc)return 0x1f;
    B*image=P(g,0x1f90),*p=P(g,0x1ef0);
    if(!image||!p||!P(image,0x420))return 0x1f;
    B*d=P(P(image,0x420),0);
    if(!d||d[8]!=2||P(d,0)!=board||D(d,PREFIX+8)!=MARKER)return 0x1f;
    U size=D(d,PREFIX+4),seq=0;
    if(!size||!P(g,0x2b8)||!native_sync(p))return 0x1f;
    B rpc[24]={0},cmd[32]={0},ack[48]={0};
    Transfer391 pd={0};
    A timer[8]={0};
    if(op==1){
        if(!board[0x4e]||!data||!length||length>256||address>size||length>size-address||
           !P(g,0x3b8))return 0x1f;
        /* Avoid recursing into a synchronous queue on a halted Falcon. */
        if(((Reg)P(g,0x3b8))(g,0,0,0x10a100)&0x10)return 0x65;
        cmd[0]=12;cmd[1]=32;cmd[4]=1;cmd[5]=board[1];
        W(cmd,6)=length;D(cmd,8)=address;ack[1]=48;
        pd.out.data=data;pd.out.offset=8;pd.out.len=256;pd.out.extra=length;
    }else{
        B*power=P(g,0x1f98);
        U start=D(d,PREFIX);
        if(!power||start<16||!P(power,0x5f8))return 0x1f;
        U rc=((Base)P(power,0x5f8))(g,power,&start);
        if(rc)return rc;
        if((start&4095)||start>0xffffffffu-size)return 0x1f;
        rpc[0]=12;rpc[12]=board[1];D(rpc,16)=start;D(rpc,20)=start+size;
        envelope391(cmd,ack,&pd,rpc,24,12);
    }
    ((Begin391)P(g,0x2b8))(g,0,(B*)timer,0);
    U rc=native_sync(p)(g,p,cmd,ack,&pd,1,0,0,&seq,(B*)timer);
    if(rc)return rc;
    if(!op)return result391(ack,rpc,12,0,0);
    if(ack[0]!=12||ack[1]<7||ack[1]>48||ack[5]!=1||ack[6])return 0xffff;
    return 0;
}
