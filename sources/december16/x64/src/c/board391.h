#ifndef BOARD391_H
#define BOARD391_H
#include "commands391.h"
extern U pmu_acquire391(B*,B*,B**);
extern void pmu_release391(B*,B*);
typedef void (*Begin391)(B*,U,B*,U);
typedef B (*Rail391)(B*,B*,U);
static inline B*object391(B*group,U i){return P(P(group,8),i*8);}
static inline int active391(const B*buffer,U i){return !!(D(buffer,4+4*(i/32))&(1u<<(i%32)));}
static inline U volt_group(U k){return k==2?0x9d8:k==1?0x7b8:0x5a0;}
U volt_table391(B*,B*,const B*,B*);
U clock_table391(B*,B*,const B*,B*);
U states391(B*,B*,const B*,B*);
U vfe_table391(B*,B*,const B*,B*);
#endif
