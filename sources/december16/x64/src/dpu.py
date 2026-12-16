"""01698D1A display Falcon, including the November 9 GC6 handoff."""
import coff
from images import check
from pebuild import assemble

SITES=(
    (0x298a87,"4084ff794441b9947062004533c033d2488bce0fbaeb07","interrupt_and_ack"),
    (0x33f029,"c744242090000000","enable"),
    (0x440068,"4c8b46284c8d4c2448","initial_queue"),
    (0x2991b2,"8bd84d85ff","route"),
    (0x299800,"8b834c18000089842480000000","command"),
    (0x298fcc,"41b8b80c0000","allocate"),
    (0x341bb9,"48898f20100000","snapshot"),
    (0x299379,"e862dddaff","inline"),
    (0x29939b,"e840dddaff4c8b9f381d0000","handoff"))
def install(e,late):
    guards={
        0x129a9d:"48ffa0b0160000",0x129aa8:"48ffa0a8160000",0x129ab3:"48ffa0a0160000",
        0x259b4b:"488b8b70030000",0x259a01:"4c8d87ec030000",0x259a11:"4439b7f0030000",
        0x37e66b:"8990d0040000",0x2988c9:"c7470400706200",
        0x43ff88:"488b82c0010000",0x43ff93:"488bb8f0000000",0x440052:"488bb3d8040000",
        0x440074:"4981c050010000",0x44007e:"ff93b0000000",0x4fa85a:"8b8e94000000",
        0x299785:"c644246803c64424691c",0x2997bd:"8b4820",0x2997d2:"0fb68388170000",
        0x298fa8:"498d9df81c0000",0x2996a1:"4c8babb01c0000",0x341b70:"0fb683481d0000",
        0x299372:"488d8be4000000",0x299387:"488b97101d0000488b8f381d0000",
        0x2993a7:"4c899b20100000",0x33f01b:"41b910706200",
        0x2991ac:"ff9010010000",0x298a9e:"ff96b8030000",0x298ad0:"41b904706200"}
    for site,expected in guards.items():
        check(e.p.raw(site,len(expected)//2).hex()==expected,"DPU guard "+hex(site))
    s=coff.link(e,"dpu",["dpu.c"],dict(native_move=0x470e0,late_ucode=late))
    e.hook(0x43ffb2,"ff9330040000",s["dpu_parse"],"DPU init packet normalization",True)
    for which,(site,old,label) in enumerate(SITES):
        b=assemble("dpu.asm",DEST=e.here(code=True),WHICH=which,LATE=late,
            ROUTING=s["dpu_routing"],CURRENT=s["dpu_current"],
            INLINE=s["dpu_inline"],HANDOFF=s["dpu_handoff"])
        e.hook(site,old,e.fn("dpu."+label,b,chain=site),"GP107/8 DPU "+label)
    e.notices["dpu"]=dict(protocol=0x01698d1a,guards=len(guards),provider=hex(late),sites=len(SITES)+1)
