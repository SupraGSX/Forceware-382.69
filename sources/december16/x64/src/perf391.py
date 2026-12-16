"""PERF requests including INFO6 and the XP table serializers."""
from images import check
from pebuild import assemble
import coff
SITES=((0x3bb66d,0x3bb755),(0x3bb77d,0x3bb865),(0x3bb20d,0x3bb276))
def install(e,rpc,surface):
    for r,b in {0x3ba592:"c744245cd8000000",0x3ba5ab:"c7442474d8000000",
        0x3979ba:"4c8ba1881e0000",0x397af1:"4983bf900d000000",0x12546f:"488982d8030000",
        0x108293:"8b855c320200",0x3d9dfb:"443887e20a0000",0x3bb227:"80b85509000000",
        0x3bb234:"83ba307c000000",0x3bb246:"4881c2407c0000",0x3bb6a1:"4881c2f8770000",
        0x3bb7b1:"4881c2187a0000"}.items():
        check(e.p.raw(r,len(b)//2).hex()==b,"PERF "+hex(r))
    ex=dict(rpc,xp_serialize391=0x1801e0)
    ex.update({k:surface[k] for k in ("pmu_acquire391","pmu_release391")})
    s=coff.link(e,"perf391",["perf391.c"],ex)
    e.hook(0x3ba611,"ff9348030000",s["perf391"],"PERF INFO and small RPCs",True)
    for i,(site,end) in enumerate(SITES):
        blob=assemble("perf391.asm",DEST=e.here(code=True),LATE=rpc["late_ucode"],KIND=i,
                      TARGET=s["perf_table391"],FINISH=end,RESUME=site+7)
        e.hook(site,"80bac880000000",e.fn("perf.table"+str(i),blob,chain=site),"PERF table "+str(i))
