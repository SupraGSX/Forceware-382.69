"""XP x64 memory PLL, state plan and three controller call sites."""
from pebuild import assemble
from images import check
import coff

def install(e,late):
    for r,b in {0x2e6f84:"41ff942430060000",0x2e6f28:"498b7878",0x3e215c:"80bfe10a000000",
             0x3e66c2:"4438a2e20a0000",0x3f2257:"488d8ad44e0000",0x3f226d:"e8be050400",
             0x3f2534:"83b8700a000003",0x3f2541:"80b85c08000000",0x3f254e:"80babc4c000000",
             0x3f255b:"80bad14c0000ff",0x3e6a25:"48ffe0"}.items():
        check(e.p.raw(r,len(b)//2).hex()==b,("plan field",hex(r)))
    api=coff.link(e,"plan391",["plan391.c"],dict(initial_plan391=0x2f6040,read_mask391=0x432830,late_ucode=late))
    for i,(site,expected,name) in enumerate((
        (0x2e6f38,"e803f10000","memory_plan391"),
        (0x3e6608,"39ab78450200","compact_plan391"),
        (0x3e6a03,"498b8424d0040000","clock_transition391"))):
        b=assemble("plan391.asm",DEST=e.here(code=True),WHICH=i,LATE=late,TARGET=api[name])
        e.hook(site,expected,e.fn("plan."+name,b,chain=site),"391 "+name)
    e.hook(0x3e68e6,"ff93d0040000",api["clock_transition391"],"391 controller disable",True)
    e.hook(0x3f4b7c,"ff97d0040000",api["clock_event391"],"391 event controller",True)
