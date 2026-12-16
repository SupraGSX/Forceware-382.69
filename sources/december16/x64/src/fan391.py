"""Board-specific fan setup, activation and status for GP107 and GP108."""
import coff
from images import check
from pebuild import assemble

SITES=(
    (0x3ee697,"4c8b99f01e0000","fan_query391"),
    (0x3eeab0,"488bc448895810","fan_load391"),
    (0x3eedf0,"48895c2410","fan_device391"),
    (0x3eef10,"48895c2410","fan_control391"),
)
def install(e,rpc,surfaces):
    for r,b in {0x5055f8:"888381000000",0x50564a:"450fb68081000000",
        0x180966:"488d0593eeffff48898198000000",0x17f8b8:"ff5618",
        0x3ee6d7:"498b4108",0x3ee716:"4983c110",0x3ee9ba:"488bb9781e0000",
        0x3eee31:"4881c218150000",0x3eef51:"4881c250190000",0x3eead8:"c682fa12000000",
        0x3eedfd:"0fb68204130000",0x3eef1d:"0fb6823c170000",
        0x4d4b40:"4c8d5774",0x4d4b61:"8b8780000000",0x3eedaa:"c68477fc12000001"}.items():
        check(e.p.raw(r,len(b)//2).hex()==b,("fan field",hex(r)))
    ex={k:rpc[k] for k in ("new_pool391","free_pool391","status391")}
    ex.update({k:surfaces[k] for k in ("pmu_acquire391","pmu_release391")})
    api=coff.link(e,"fan391",["fan391.c"],ex)
    for i,(site,original,key) in enumerate(SITES):
        body=assemble("fan391.asm",DEST=e.here(code=True),WHICH=i,TARGET=api[key],LATE=rpc["late_ucode"],
                      RESUME=site+len(original)//2)
        e.hook(site,original,e.fn("fan."+key,body,chain=site if not i else None),"391 "+key)
