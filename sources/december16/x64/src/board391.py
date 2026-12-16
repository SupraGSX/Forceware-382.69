"""Translate board-object requests on the private firmware provider."""
from images import check
from pebuild import assemble
import coff
GROUPS=((0x3b04aa,0x5c0),(0x3ae747,0x7d8),(0x3ad83e,0x9f8))
def install(e,rpc,surface):
    for r,b in {0x1803fc:"488b91f01e0000",0x18063f:"440fb7422c",0x18066f:"4c8d4328",
        0x180786:"807a40ff",0x1805a7:"4c8d9c24f0000000",0x17fa9f:"4d8b4108",0x17faad:"498b04c0",
        0x4d80a2:"66894666",0x3ad3de:"ff96f8020000",0x4aa88c:"ff9728020000",0x4aa8a1:"488b8fa8050000",
        0x3a9bf7:"4488a740080000",0x3ad836:"488bcd",0x3ae73f:"488bcd",0x3b04a2:"498bcc",
        0x3f1d3a:"80bad929000030",0x3f649f:"0fb687280900008843240fb68729090000884325",
        0x3f3ed5:"c7805c06000010270000488b83b04c0000",0x3f407b:"0fb64740",0x3f4097:"0fb74742",
        0x3e219b:"b860cf0000",0x3e21b1:"488d9708200200",0x4d0250:"48895c24084889742410",
        0x4d028b:"e870f5caff",0x12311c:"488d05edd92200488982f8030000488d051fda2200"}.items():
        check(e.p.raw(r,len(b)//2).hex()==b,"board object "+hex(r))
    ex=dict(rpc)
    ex.update({k:surface[k] for k in ("pmu_acquire391","pmu_release391")})
    ex["serialize_equations391"]=0x4d0250
    sources=["board391.c","voltage391.c","clock391.c","vfe391.c","clockcmd391.c","curve391.c"]
    s=coff.link(e,"board391",sources,ex)
    e.hook(0x3d8ecb,"ff9748030000",s["curve_sync391"],"391 curve blocking",True)
    e.hook(0x3d8ed3,"ff9740030000",s["curve_async391"],"391 curve queued",True)
    e.hook(0x3f246a,"ff9348030000",s["clockcmd391"],"391 clock commands",True)
    cal=assemble("calibration391.asm",DEST=e.here(code=True),LATE=rpc["late_ucode"])
    e.hook(0x3f2d81,"807f400a7518",e.fn("calibration.fuses",cal,chain=0x3f2d81),"391 calibration read")
    e.hook(0x3a9bf1,"ff9748030000",s["voltage391"],"voltage commands",True)
    for i,(site,off) in enumerate(((0x1803f7,None),*GROUPS)):
        expected=b"\x33\xc0\x48\x8b\xea" if off is None else b"\xc6\x83"+off.to_bytes(4,"little")+b"\x1d"
        b=assemble("board391.asm",DEST=e.here(code=True),WHICH=i,LATE=rpc["late_ucode"],
                   TARGET=s["board391"],OFFSET=off or 0,RESUME=site+len(expected))
        e.hook(site,expected,e.fn("board.entry"+str(i),b,chain=site),"391 board objects "+str(i))
    return s
