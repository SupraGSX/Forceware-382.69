#ifndef BIOS391_H
#define BIOS391_H
#include "fw391.h"
/* The XP ROM loader at 3537c9 and its adjusted table getters agree on
   these fields. Test both spans before forming a ROM pointer. */
static inline B *bios_of(B*g){return g?P(g,0x1ea8):0;}
static inline const B *bios_span(B*b,U offset,U need){
    B*image=P(b,0x840);
    U size=D(b,0x848);
    if(!image||!offset||!size||size>0x100000)return 0;
    if(offset>D(b,0x1b80)){
        U add=D(b,0x1b7c);
        if(offset>0xffffffffu-add)return 0;
        offset+=add;
    }
    if(offset>size||need>size-offset)return 0;
    return image+offset;
}
#endif
