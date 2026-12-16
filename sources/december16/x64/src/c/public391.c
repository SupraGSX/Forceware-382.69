#include "fw391.h"
extern B*xp_state391(B*,U);
typedef U (*DomainId)(B*,U);
typedef U (*Quantize)(B*,B*,U*,B,B,B);

/* Public bounds remain in nominal coordinates. Convert both endpoints
 * before updating the row so a failed callback never publishes a half. */
U nominal391(B*g,B*perf,U index,B*row){
    if(!g||D(g,0xcb0)!=0x130||(D(g,0xcac)!=7&&D(g,0xcac)!=8)||
       !late(g)||(row[8]!=2&&row[8]!=3))return 0;
    B*state=xp_state391(perf,index);
    if(!state||!(D(state,0x48)&0x400))return 0;
    B*c=P(g,0x1e70);
    if(!c||!P(c,0x2e0))return 0;
    U id=((DomainId)P(c,0x2e0))(c,D(row,0)),mask=D(c,0x27c0);
    B*list=P(c,0x27c8),*o=0;
    if(!list)return 0;
    for(U i=0;i<32;i++)if(mask&(1u<<i)){
        B*t=P(list,i*8);
        if(t&&t[0x48]==id){o=t;break;}
    }
    if(!o||o[0x48]==31||(*o!=4&&*o!=5)||!P(o,0x110))return 0;
    U lo=D(row,12)/1000,hi=D(row,16)/1000;
    if(!lo||lo>65535||!hi||hi>65535)return 0;
    Quantize adjust=(Quantize)P(o,0x110);
    U s=adjust(g,o,&lo,1,1,1);
    if(s)return s;
    s=adjust(g,o,&hi,1,1,1);
    if(s)return s;
    D(row,12)=(U)(H)lo*1000;
    D(row,16)=(U)(H)hi*1000;
    return 0;
}
