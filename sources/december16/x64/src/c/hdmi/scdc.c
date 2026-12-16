/* Per-GPU and per-connector setup confirmation. No locks are held during
 * I2C operations or delay. Both keys are full native XP x64 pointers. */
typedef unsigned int U;
typedef unsigned char B;
#define W(p,o) (*(U*)((B*)(p)+(o)))
#define P(p,o) (*(B**)((B*)(p)+(o)))
struct Slot {B *gpu,*connector;U generation,active,seen,ok,attempts,last;};
struct State {volatile U lock;U serial;struct Slot slots[32];};
_Static_assert(sizeof(struct State)==1288,"SCDC state layout");
extern struct State *state_address(void);
extern void delay_native(U);
typedef U (*Write)(B*,B*,U,B,B,B);
typedef U (*Read)(B*,B*,U,B,B,B*);
static U lock(struct State*s){return __sync_bool_compare_and_swap(&s->lock,0,1);}
static void unlock(struct State*s){__sync_lock_release(&s->lock);}

U transaction(B*gpu,B*connector,U command){
    struct State*s=state_address();
    if(!lock(s))return 2;
    struct Slot*p=0,*free=0;
    for(U i=0;i<32;i++){
        struct Slot*q=s->slots+i;
        if(!q->active&&!free)free=q;
        if(q->active&&q->gpu==gpu&&q->connector==connector)p=q;
    }
    U result=2;
    if(command==0xd8434401U){
        if(!p)p=free;
        if(p){
            *p=(struct Slot){gpu,connector,++s->serial,1,0,0,0,0};
            result=1;
        }
    }else if(command==0xd8434402U&&p){
        result=p->seen&&p->ok?1:2;
        p->active=0;
    }
    unlock(s);
    return result;
}

U rr554(B*gpu,B*connector,B*io){
    B config=0;
    U status=((Read)P(io,0x4b8))(gpu,io,W(connector,0x69c),0xa8,0x30,&config);
    if(status||!(config&1))return status;
    return ((Write)P(io,0x4c0))(gpu,io,W(connector,0x69c),0xa8,0x30,config&~1U);
}

U setup554(B*gpu,B*connector,B*io,U value){
    struct State*s=state_address();
    U generation=0,already=0,index=32;
    if((value&3)==3&&lock(s)){
        for(U i=0;i<32;i++){
            struct Slot*p=s->slots+i;
            if(p->active&&p->gpu==gpu&&p->connector==connector){
                index=i;generation=p->generation;already=p->ok;break;
            }
        }
        unlock(s);
    }
    Write write=(Write)P(io,0x4c0);
    U bus=W(connector,0x69c),attempts=0,status;
    U limit=index<32&&!already?3:1;
    do{
        status=write(gpu,io,bus,0xa8,0x20,value);
        attempts++;
        if(!status||attempts==limit)break;
        delay_native(2);
    }while(1);
    if(index<32&&lock(s)){
        struct Slot*p=s->slots+index;
        if(p->active&&p->generation==generation&&p->gpu==gpu&&p->connector==connector){
            p->seen=1;p->ok|=!status;p->attempts+=attempts;p->last=status;
        }
        unlock(s);
    }
    rr554(gpu,connector,io);
    return status;
}
