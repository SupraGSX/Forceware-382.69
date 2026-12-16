"""Map XP's 8 CRT / 24 digital mask and the November scaling decisions to x64."""
from images import check
PIN="97527ca7e5895a1b9d34026c55c0d905dc324801b591effc51eb2fbeb00800b3"

def install(e):
    p=e.p
    check(p.sha==PIN and p.raw(0x16ff67,4).hex()=="84c07425","scaling branch")
    def change(r,old,new,msg):e.edit(r,bytes.fromhex(old),bytes.fromhex(new),msg)
    # Native loops already scan relative bit positions, including out-of-range.
    # Keep analog CRT and invalid-type exits. Digital now covers bits 8..31.
    change(0x875f4,"740c","7431","no separate TV range")
    change(0x875fa,"418d49108bc1eb11b8080000008bc8eb08",
        "b908000000b818000000eb0d9090909090","24 digital bits from bit 8")
    change(0x876dc,"b80000ffff","b800ffffff","digital mask")
    change(0x876e3,"b800ff0000","b800000000","legacy analog TV mask")
    change(0x159339,"f7c30000ffff","f7c300ffffff","update cached scaling for digital outputs")
    change(0x16ff6b,"e931feffff","e920000000","use the native default after HDTV capability check")
    change(0x180402,"42f684016816090040","42f684016816090000","continue native scaling choices on HDTV")
    change(0x18541a,"741e","74be","reject nonexistent TV in reverse lookup")
    for pos in (0x185426,0x185430):change(pos,"bb00000100","bb00010000","digital reverse lookup")
    change(0x1854e7,"f7c200ff0000","f7c200000000","mask to type legacy range")
    change(0x1854fb,"f7c20000ffff","f7c200ffffff","mask to type digital range")
    change(0x185522,"be00000100bf10000000","be00010000bf18000000","relative digital index")
    change(0x185545,"41f7c40000ffff","41f7c400ffffff","digital enumeration")
