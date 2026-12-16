"""Private initialization and bounded reads. No flash writes."""
from images import check
from pebuild import assemble
import coff

def install(e,rpc):
    for r,b in {0x4ff10f:"ba38000000",0x4febb1:"e9faf1b5ff",0x4ff04c:"41ff5258",
        0x3a402d:"c6474e00",0x3a409a:"498b9424c81e0000",0x3a3f96:"488b9820040000",
        0x3a3f74:"488b91901f0000",0x4acc6c:"41ff95f8050000"}.items():
        check(e.p.raw(r,len(b)//2).hex()==b,("ROM field",hex(r)))
    s=coff.link(e,"rom391",["rom391.c"],dict(late_ucode=rpc["late_ucode"],status391=rpc["status391"],
        rom_base391=0x4ff100,rom_alloc391=0x471b0,rom_free391=0x5ddb0))
    e.hook(0x4accb4,"e847240500",s["rom_factory391"],"391 ROM descriptor",True)
    b=assemble("rom391.asm",DEST=e.here(code=True),LATE=rpc["late_ucode"],TARGET=s["rom_command391"])
    e.hook(0x3a3c40,"4c8bdc49895b08",e.fn("rom.transport",b),"391 ROM initialization and read")
