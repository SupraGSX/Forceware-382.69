#ifndef PMGR391_H
#define PMGR391_H
#include "board391.h"
enum { AVAILABLE=0xcc8, ACTIVE=0xcca, FLAGS=0xce0 };
static inline B *power_of(B*g){return g?P(g,0x1f98):0;}
static inline int posted(B*obj,U index){return !!obj[FLAGS+2*index+1];}
static inline void mark(B*obj,U index){W(obj,FLAGS+2*index)=0x101;}
#endif
