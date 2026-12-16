"""Per-adapter BIOS corrections for XP GP107."""
import coff
from pebuild import assemble
from images import check

NATIVE=dict(xp_channel_log=0x615d0,errata_native_bus=0x310050,errata_native_states=0x332d50,
    errata_native_monitor=0x395500,errata_native_parse=0x4878c0,
    errata_native_devinit=0x2c9080,errata_native_memclock=0x2e6aa0)

def install(e):
    guards={0x352320:"8b81500d0000",0x352364:"0fb6815a0d0000",0x352396:"0fb6815f0d0000",
            0x332d67:"81b84c09000056c63c01",0x36c932:"4c8b6120488b7910",0x36c9f2:"884724",
            0x36ca03:"488d4f26",0x36ca0d:"41b807000000",0x36ca5f:"4c8d443830",
            0x36cba0:"8bc6",0x36cb76:"742a"}
    guards.update({0x2c9089:"e812da0100",0x2c909c:"ff93b8030000",0x285330:"0fb781620c0000",
        0x3e0e68:"8b915c320200",0x3e0e73:"0fb68177320200",0x3866a7:"4c8d82180f0000",
        0x4aaab0:"4883c774",0x3d823f:"4d8d842480610000",0x3d8264:"4138842484610000",
        0x3d8272:"4180bc2499610000ff",0x3d8281:"41388424a4630000",0x3d828f:"4180bc24b9630000ff",
        0x3d2f9f:"ff9370200200",0x4cfe1e:"8b4f44",0x4cfe24:"8b4f48",0x504f3d:"488d5770"})
    guards.update({0x1ed6e4:"488b82186f0200",0x1ed6f6:"4d6bc91c",0x1ed709:"e8c23ee7ff",
                   0x1ed796:"448d8e04a51000",0x1ed7a4:"ff9580030000"})
    for k,v in guards.items():
        check(e.p.raw(k,len(v)//2).hex()==v,("GP107 INFO field",hex(k)))
    api=coff.link(e,"errata391",["errata391.c"],NATIVE)
    e.hook(0x3d824d,"e86ef60a00",api["equations391"],"GP107 BIOS VFE equations",True)
    b=assemble("errata391.asm",DEST=e.here(code=True),WHICH=0,INFO=api["info391"])
    e.hook(0x36cba2,"488b5c2448",e.fn("pmgr.info",b,chain=0x36cba2),"GP107 topology INFO")
    return api
