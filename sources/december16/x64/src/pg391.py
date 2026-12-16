"""Power gating, per-state controller policy and minimum residency."""
from images import check
from pebuild import assemble
import coff

# XP AMD64 engine factory 4b1fa0. The 258-byte base object is still
# initialized by its own native type, binding and completion methods.
NATIVE=dict(pg_stock=0x4b1fa0,pg_alloc=0x118200,pg_clear=0x47890,
    pg_init=0xba5d0,pg_cast=0xba600,pg_class=0x89fc70,pg_parent_class=0x862900,
    pg_ctor=0x4b1f10,pg_finish=0x1b7840,pg_free=0x5ddb0,pg_old_method=0xa5940)
SITES=((0x39288b,"e810f71100","allocate"),(0x391f67,"4885d27417","update"),
       (0x4b382d,"c643fc01c703ff3f0000","row"),(0x4b3890,"4c8ba42490000000","parsed"),
       (0x3924b8,"440fb68424c0000000","clock_filter"),(0x39206f,"440fb6d8498bcb","cache"),
       (0x204aac,"488b9424980000004c8d8c2490000000488b8af8040000448be0","clock_reset"),
       (0x204b4f,"488b442428","latency"),(0x204b8d,"83c2644103cc","residency"))
def install(e,late):
    for r,b in {0x4b1fb2:"b958020000",0x4b1fd2:"488d1597dc3e00",0x4b1fe1:"488d1518093b00",
        0x4b1439:"4489ab88010000",0x4b14a0:"c783b8010000ff3f0000",
        0x4b38b4:"8bc6ebd8",0x392069:"ff93a8020000",0x392116:"ff93c0010000",
        0x391f60:"450fb6e9488bf1",0x3921f8:"8bc5488b9c24a8000000",
        0x4b36cb:"488b91781f0000",0x204b16:"88442420",
        0xa5950:"b856000000",0x3507fc:"8b89f0090000",0x3508bc:"8b89fc090000"}.items():
        check(e.p.raw(r,len(b)//2).hex()==b,("PG owner",hex(r),e.p.raw(r,len(b)//2).hex()))
    marker=e.fn("pg.method",assemble("pg391.asm",DEST=e.here(code=True),WHICH=0))
    s=coff.link(e,"pg391",["pg391.c","ms391.c"],dict(NATIVE,pg_marker391=marker,late_ucode=late))
    names=dict(FACTORY="pg_factory391",UPDATE="pg_update391",ROW="ms_row391",PARSED="ms_parsed391",
               FILTER="ms_filter391",WORD_FN="ms_word391",READY_FN="ms_ready391",LATENCY="ms_latency391")
    for i,(site,b,name) in enumerate(SITES,1):
        body=assemble("pg391.asm",DEST=e.here(code=True),WHICH=i,**{k:s[v] for k,v in names.items()})
        e.hook(site,b,e.fn("pg."+name,body,chain=site if i>1 else None),"391 PG "+name,i==1)
    e.hook(0x391d4a,"ff9740030000",s["pg_submit391"],"MS command formatting",True)
    e.hook(0x4b5260,"ff9540030000",s["psi_submit391"],"PSI rail commands",True)
    e.notices["pg_marker"]=hex(marker)
