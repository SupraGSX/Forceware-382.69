#ifndef RPC391_H
#define RPC391_H
#include "fw391.h"
typedef void (*Done391)(B*,B*,B*,U,U);
typedef struct {B*data;U offset,len,extra,pad;} Region391;
typedef struct {Region391 in,out;} Transfer391;
_Static_assert(sizeof(Transfer391)==48,"native XP AMD64 transfer descriptor");
typedef U (*Submit391)(B*,B*,B*,B*,Transfer391*,U,Done391,B*,U*,B*);
typedef U (*Enqueue391)(B*,B*,U,B*,B*);
typedef U (*Reserve391)(B*,B*,B*,B*,B*);
extern B*new_pool391(U,A,U);
extern void free_pool391(void*);
extern const H*status391(void);
static inline U fw_result(B status){return status391()[status];}
static inline void bind_rpc(Transfer391*d,B*rpc,U size){
    d->in.data=d->out.data=rpc;
    d->in.offset=d->out.offset=4;
    d->in.len=d->out.len=size;
    d->in.extra=d->out.extra=0;
    d->in.pad=d->out.pad=0;
}
static inline Submit391 native_submit(B*p){return (Submit391)P(p,0x340);}
#endif
