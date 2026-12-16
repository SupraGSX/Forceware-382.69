#include "fw391.h"
struct Descriptor { U base; const B*data; U entries; };
_Static_assert(sizeof(struct Descriptor)==24,"XP x64 gate table stride");
typedef U (*ReadBoot)(B*,U,U,U);
typedef U (*Lookup)(B*,U,const struct Descriptor*,U,B**);
extern const struct Descriptor *gate_tables(void);
extern U xp_blcg(B*,U,B**);
extern U xp_slcg(B*,U,B**);
extern U xp_block_lookup(B*,U,const struct Descriptor*,U,B**);
static int current(B*g){
    if(!g)return 0;
    U family=D(g,0xcb0),die=D(g,0xcac);
    if(family||die)return family==0x130&&(die==7||die==8);
    ReadBoot read=(ReadBoot)P(g,0x3b8);
    if(!read)return 0;
    U boot=read(g,0,0,0)&0x1ff00000;
    return boot==0x13700000||boot==0x13800000;
}
U blcg391(B*g,U base,B**out){
    if(!current(g)||base!=0x400000)return xp_blcg(g,base,out);
    return xp_block_lookup(g,base,gate_tables(),1,out);
}
U slcg391(B*g,U base,B**out){
    if(current(g)){
        const struct Descriptor *t=gate_tables();
        for(U i=1;i<5;i++)if(t[i].base==base)
            return ((Lookup)P(g,0x720))(g,base,t+i,1,out);
    }
    return xp_slcg(g,base,out);
}
