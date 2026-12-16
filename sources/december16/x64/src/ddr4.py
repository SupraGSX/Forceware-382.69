"""GP108 DDR4 timing, periodic calibration, drive and single-partition script."""
from images import check
from pebuild import assemble
import coff

SITES=(
    (0x273b79,"4c8bd84885c0","vref_read"),
    (0x273c1e,"85c0751b83bb0c14000010","vref_merge"),
    (0x34cc40,"8bc1c1e804","periodic"),
    (0x2e888e,"4438b7a10e0000","drive"),
    (0x2e88c2,"4438b7af0e0000","quse"),
    (0x2e8933,"4439742454","calibrate"),
    (0x2838f2,"4584f64c8b742438","barrel"))
def install(e):
    guards={0x134cc8:'48b8000000000000400048858610140000',
       0x283575:"8ba8f0010000",0x273b44:"8b8268340000",0x273b67:"448b826c340000",
       0x2e7821:"83bf0c1400000c",0x2e76cc:"488bbe281e0000",0x2741a2:"41b9381f9a00",
       0x27420b:"ba381f9a00",0x12d3f0:"69d2e803000044",0x12d410:"69d2e803000044",
       0x615ff:"b89000000041b18b4889",0x34c5e9:"4c8bf1",
       0x34cb0f:"8843418b842484000000884b42",0x2e88cb:"418b9c24b4020000",
       0x2e8984:"8b9c24cc000000",0x2838bf:"81e5fffffbdf4d8bc5488bd681cd0000209849",
       0x2838d7:"ff9698090000",0x2e886e:"c7442420000e0000ff97b00c0000",
       0x273bed:"8b8310140000",0x2e8889:"e8124ce4ff",0x12d4a0:"48895c24084889742410"}
    for pos,data in guards.items():
        check(e.p.raw(pos,len(data)//2).hex()==data,"DDR4 native site "+hex(pos))
    ext=dict(script_write=0x12d4a0,script_delay=0x12d410,script_wait=0x12d3f0,native_record=0x615d0)
    symbols=coff.link(e,"ddr4",["ddr4.c"],ext)
    for num,(site,old,key) in enumerate(SITES):
        b=assemble("ddr4.asm",DEST=e.here(code=True),WHICH=num,
            CALIBRATE=symbols["ddr4_calibrate"],BARREL=symbols["ddr4_barrel"])
        dest=e.fn("ddr4."+key,b,chain=site)
        e.hook(site,old,dest,"GP108 DDR4 "+key)
    e.notices["ddr4"]=dict(family=0x130,die=8,memory=12,native_guards=len(guards),sites=len(SITES))
