/* XP x64 mode preparation. Ordinary capability queries remain passive. */
typedef unsigned int U;
typedef unsigned char B;
struct request { U command,size; U *payload; };
_Static_assert(sizeof(struct request)==16,"XP x64 packet header");
extern U mode_io(void*,U,struct request*,U,U*,U,U*);
extern U native_configure(B*,U,U,U,U,U,U,U,U,U);

static U query(B *device,U mask,U *packet){
    U returned=0;
    struct request req={0x782e,0x34,packet};
    if(!device || !(mask&0xffffff00) || (mask&(mask-1)))return 1;
    for(U i=0;i<13;i++)packet[i]=0;
    packet[0]=0x12;
    packet[11]=0x44505031;
    packet[12]=mask;
    return !!mode_io(*(void**)(device+8),0x232ee0,&req,sizeof(req),packet,52,&returned);
}
U prepare_query(B *device,U mask,U *packet){
    U rc=query(device,mask,packet);
    if(rc || (packet[3] && packet[4]))return rc;
    native_configure(device,mask,0,0,~0u,~0u,~0u,~0u,0,0);
    return query(device,mask,packet);
}
