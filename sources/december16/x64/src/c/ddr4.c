/* XP AMD64 GP108 DDR4 script pieces. The driver owns execution and timing.
 * The GP108 DDR4 decision is made by the assembly adapters before dispatch.
 * Maintain the original 11-9 access order, including reads around delays. */
typedef unsigned int u32;
typedef unsigned char u8;
typedef u32 (*Map)(u8 *, u8 *, u32, u32, u32);
typedef u32 (*Read)(u8 *, u32, u32, u32);
extern void script_write(u8 *, u32, u32);
extern void script_delay(u8 *, u32);
extern void script_wait(u8 *, u32);
extern void native_record(void *, u32);

static inline u32 address(u8 *gpu, u8 *fb, u32 index) {
    return (*(Map *)(fb+0xcb0))(gpu, fb, 0, 0, index);
}
static inline u32 read_reg(u8 *gpu, u8 *fb, u32 index) {
    u32 a=address(gpu,fb,index);
    return (*(Read *)(gpu+0x3b8))(gpu,0,0,a);
}
static inline void emit(u8 *gpu, u8 *fb, u8 *script, u32 index, u32 data) {
    script_write(script,address(gpu,fb,index),data);
}
void ddr4_calibrate(u8 *gpu, u8 *fb, u8 *script, u32 flags, u32 *pwrd, u32 enabled) {
    int periodic=!!(flags&4u);
    if (!(enabled & 0xffu)) {
        if (periodic)native_record((void *)0,1);
        emit(gpu,fb,script,0x1f50,12);
        return;
    }
    u32 data=read_reg(gpu,fb,0x670);
    u32 spare=read_reg(gpu,fb,0x60c);
    u32 before=*pwrd;
    *pwrd=before&0xfcffffffu;
    if (*pwrd!=before)emit(gpu,fb,script,0x824,*pwrd);
    emit(gpu,fb,script,0x1f50,periodic?8:12);
    emit(gpu,fb,script,0x670,(data&0xf0ffffffu)|0x80000000u);
    script_delay(script,10);
    emit(gpu,fb,script,0x670,data&0x70ffffffu);
    if (periodic)emit(gpu,fb,script,0x1f50,10);
    emit(gpu,fb,script,0x60c,spare|2u);
}
void ddr4_barrel(u8 *gpu, u8 *fb, u8 *script, u32 value) {
    script_wait(script,1);
    for (u32 lane=0;lane<8;lane++)emit(gpu,fb,script,0xc20+12*lane,value);
    script_wait(script,1);
}
