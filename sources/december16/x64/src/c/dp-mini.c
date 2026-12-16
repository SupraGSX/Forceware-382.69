/* XP Professional x64 DP receiver discovery. The packet fields and the
 * receiver record are 32-bit scalar values on both ABIs. Only the context
 * and the buffers cross this interface as native-width pointers. */
typedef unsigned int U;
typedef unsigned char B;
#define D(p,o) (*(U*)((B*)(p)+(o)))
#define PREPARE 0x44505031u
extern U query_pair(U,U,U,U);
extern U probe_native(void*,U,U);
extern void *clear_native(void*,U,__SIZE_TYPE__);
extern U aux_native(void*,U,void*,U,U,U,U);
extern U parse_native(B*,U,void*,U);

void *init_query(B *packet4,U zero,__SIZE_TYPE__ length){
    U prior=D(packet4,0x28);
    void *ret=clear_native(packet4,zero,length);
    if(prior==PREPARE)D(packet4,0x28)=prior;
    return ret;
}
void report_pair(B *record,B *packet,B *context){
    U requested=D(packet,0x2c)==PREPARE;
    if(requested){
        D(packet,0x2c)=0;
        if(!(D(record,0x2d00)&255u))
            probe_native(context,D(packet,0x30),D(context,0x15b0));
    }
    U pair=query_pair(D(record,0x2d00),D(record,0x2d30),D(record,0x2d34),requested);
    D(packet,12)=pair>>8;
    D(packet,16)=pair&255u;
}
U extended_caps(B *base,U length,void *result,U bytes,void *context,U mask){
    B extra[16]={0};
    if((base[14]&128u) && !aux_native(context,mask,extra,16,0x2200,15,1)){
        U rate=extra[1],lanes=extra[2]&31;
        if(extra[0]>=base[0] && (rate==6||rate==10||rate==20||rate==30) &&
           (lanes==1||lanes==2||lanes==4)){
            for(U i=0;i<15;i++)base[i]=extra[i];
        }
    }
    return parse_native(base,length,result,bytes);
}
