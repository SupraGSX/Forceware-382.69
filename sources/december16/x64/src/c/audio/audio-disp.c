/* Adapted from the November 9 x86 ELD policy, using AMD64 XPDM layouts. */
typedef unsigned int U;
typedef unsigned char B;
#define W(p,o) (*(U*)((B*)(p)+(o)))
#define P(p,o) (*(B**)((B*)(p)+(o)))
extern U mode_io(B *,U,void *,U,void *,U,U *);
static void clearBytes(B*p,U n){while(n--)*p++=0;}

void validateEld(B*frame,B*packet,B*parsed,B skip){
    if(!packet)return;
    U bad=!parsed||W(parsed,4)!=0;
    if(frame[0x148]&&frame[0x68]&&frame[0x50]&&!skip)
        bad|=W(frame,0x74)!=0; /* native 7829/11 status */
    if((W(packet,0x70)&2)&&(bad||!(packet[0x11]>>4)||W(packet,8)>96)){
        W(packet,0x70)&=~2U;
        W(packet,8)=0;
        W(packet,0x6c)=0;
        clearBytes(packet+12,96);
    }
}

/* Submit a cleared ELD exactly once after a failed native attempt.
 * Keep the original presence and enable bits and let XPDM release its buffers. */
void failedEld(B*frame,B*packet){
    B *device=P(frame,0x130);
    if(!packet||!device)return;
    clearBytes(packet,120);
    W(packet,0)=W(device,0x114);
    W(packet,4)=W(frame,0x138);
    W(packet,0x70)=(frame[0x148]?1:0)|(frame[0x50]?4:0);
    U returned=0;
    mode_io(P(device,8),0x232fd4,packet,120,0,0,&returned);
}
