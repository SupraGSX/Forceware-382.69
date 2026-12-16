#ifndef PG391_H
#define PG391_H
#include "fw391.h"
/* NOV09 x86 PG278, PG530 and PG538 become 4c8, 7a8 and 7b8.
 * The fixed part of the XP64 engine ends at 258. */
enum { STATE=0x258, POLICY=0x25c, COUNT=0x260, LAST=0x264,
       OWNER=0x268, READY=0x26c, ROWS=0x270, UNION=0x288, VALID=0x28c,
       MASK_TAG=0x31475039, OWNER_TAG=0x33475039, HOST_TAG=0xa57d0000u };
typedef U (*PgIndex)(B*,B*,U);
typedef U (*PgSend)(B*,B*,B*,U);
extern void pg_marker391(void);
static inline B*pg_of(B*g){return g?P(g,0x1f78):0;}
static inline B*ms_engine(B*pg){return pg?P(pg,0x4c8):0;}
static inline int controller(B*pg){
    B*sel=pg?P(pg,0x7a8):0;
    return sel && D(sel,0xbc)==2;
}
static inline int gp108_ms(B*g){
    return g && D(g,0xcb0)==0x130 && D(g,0xcac)==8 && late(g);
}
static inline B*extended(B*pg) {
    B*e=ms_engine(pg);
    /* The callback slot is inside the stock allocation. Check it before
       touching the private 108-only tail on the common parser path. */
    if(!e||P(e,0x178)!=(B*)pg_marker391||D(e,OWNER)!=OWNER_TAG)return 0;
    return e;
}
int gp107_ms(B*);
#endif
