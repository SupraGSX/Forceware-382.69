"""Power manager load, teardown and board table transports."""
from pebuild import assemble
from images import check
import coff

def install(e,rpc):
    for r,b in {0x38898a:"80bf6509000000",0x3889b2:"c685ca0c000000",
        0x388bab:"c682c90c000000",0x388e69:"80bc77e10c000000",0x388e76:"c68477e00c000001",
        0x3895c7:"8b82f80c00008b92000d0000"}.items():
        check(e.p.raw(r,len(b)//2).hex()==b,("PMGR field",hex(r)))
    api=coff.link(e,"pmgr391",["pmgr391.c"],rpc)
    e.hook(0x388c25,"ff9340030000",api["pmgr_load391"],"391 PMGR load",True)
    b=assemble("pmgr391.asm",DEST=e.here(code=True),LATE=rpc["late_ucode"],TARGET=api["pmgr_unload391"])
    e.hook(0x3888f0,"488bc448895810",e.fn("pmgr.teardown",b),"391 PMGR teardown")
def tables(e,rpc,policy,surfaces):
    for r,b in {0x301437:"41ff942458060000",0x389155:"0fb68278200000",0x387ad6:"ff9380000000",
        0x4ab4f0:"e8abc5edff",0x38932c:"488d9758130000",0x389380:"8b9738110000",
        0x389393:"448b9f54130000",0x38933b:"8b97200f0000",0x38915c:"8b9298080000",
        0x4aab99:"0fb64770",0x386d3e:"0fb64740",0x389a56:"e8f5f2ffff"}.items():
        check(e.p.raw(r,len(b)//2).hex()==b,("power field",hex(r)))
    ex=dict(gp108_power_class2=policy["gp108_power_class2"],power_header391=0x17fd00,
            power_row391=0x4ab4e0,power_serialize391=0x1801e0)
    ex.update({k:rpc[k] for k in ("new_pool391","free_pool391","status391")})
    ex.update({k:surfaces[k] for k in ("pmu_acquire391","pmu_release391")})
    api=coff.link(e,"powertables391",["powertables391.c"],ex)
    b=assemble("powertables391.asm",DEST=e.here(code=True),LATE=rpc["late_ucode"],TARGET=api["power_table391"])
    e.hook(0x388d50,"4c8bdc49895b10",e.fn("pmgr.tables",b),"391 PMGR tables")
