"""Service pending PMU replies and notify INIT dependencies in 391 order."""
from pebuild import assemble
from images import check
SITES=((0x398719,"80bf4008000000","service"),(0x398743,"498bd5488bcb","check"),
       (0x39874f,"83f865741d","deadline"),(0x3987e4,"488b9dd8090000","early"),
       (0x39893f,"33d2498bcc","once"))
def install(e,late):
    for pos,b in {0x398700:"ff9758030000",0x3986ca:"c744247000000000",0x398728:"4883ce06",
                  0x398749:"ff93c0020000",0x3987d5:"e8a6e0ffff",0x398944:"41ff942400060000",
                  0x1db157:"488b8208030000",0x1db162:"488ba8f0000000"}.items():
        check(e.p.raw(pos,len(b)//2).hex()==b,"PMU service "+hex(pos))
    def code(n,final=0):
        return assemble("pmu_wait.asm",DEST=e.here(code=True),WHICH=n,LATE=late,FINAL=final)
    query=e.fn("pmu.final_query",code(0),40)
    for i,(site,b,name) in enumerate(SITES,1):
        e.hook(site,b,e.fn("pmu.wait."+name,code(i,query),chain=site),"PMU 391 "+name)
