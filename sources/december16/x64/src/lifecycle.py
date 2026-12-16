"""Final x86 reset and WPR parameters."""
from images import check
from pebuild import assemble
def install(e,late):
    for site,expected in {0x37e7e4:"4c8b96c81f0000",0x37e83a:"c74424300c00000041ff9270010000",
        0x39628b:"4883ba580a000000",0x3962c0:"488bbe580a0000",0x3962f9:"66837c3b1000",
        0x396311:"ff9690030000",0x39634d:"4883c378",0x1e72c:"448b430c448be54183f8067408"}.items():
        check(e.p.raw(site,len(expected)//2).hex()==expected,"lifecycle "+hex(site))
    for w,(site,b,label) in enumerate(((0x37e832,"c744242c0f000000","wpr_config"),
        (0x3962ce,"488b443b68c7443b0c03000000","reset"))):
        asm=assemble("lifecycle.asm",DEST=e.here(code=True),WHICH=w,LATE=late)
        e.hook(site,b,e.fn("lifecycle."+label,asm,chain=site),"11-9 "+label)
