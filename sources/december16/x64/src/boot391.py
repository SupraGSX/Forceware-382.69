"""Post-WPR Falcon write and PMU message layout."""
import coff
from images import check,digest
from pebuild import assemble
def install(e,late,src):
    for site,b in {0x25d077:"488b9a90040000",0x25d0b1:"4c8d8660030000",
                   0x25d0c8:"ff5350",0x25d0e0:"40887c242889442420",
                   0x25d0ef:"85c0740a",0x25d0fd:"33c0"}.items():
        check(e.p.raw(site,len(b)//2).hex()==b,"Falcon loader "+hex(site))
    s=coff.link(e,"boot391",["boot391.c"],dict(late_ucode=late,pmu_reader=0x3973a0,pmu_report=0x616c0))
    e.hook(0x25d0e9,"ff9678020000",s["final_write"],"GP107/8 SEC2 and DPU final descriptor write",True)
    table=src.raw(0xefd0d0,512)
    check(digest(table)=="f80bbe9e870e04b0aaa17e005aeb1675d87daa03175881cb2185a186ec72ce81","PMU firmware status mapping")
    statuses=e.put("boot391.status",table,16)
    for site,expected in {0x399b0f:"4c8d442420488bfa488bf1",0x399b43:"488d0546c9ffff",
                           0x399b5f:"ff97f80d0000",0x397430:"803f07",0x397441:"b840000000",
                           0x397479:"ff93c8060000",0x3974c5:"41ff9424d0000000"}.items():
        check(e.p.raw(site,len(expected)//2).hex()==expected,"INIT "+hex(site))
    for w,(site,b,n) in enumerate(((0x399b1a,"e881d8ffff","init52"),(0x39744b,"0fb64701448b842408010000","length"))):
        blob=assemble("boot391.asm",DEST=e.here(code=True),WHICH=w,LATE=late,STATUS=statuses,TRANSLATE=s["pmu_init391"])
        e.hook(site,b,e.fn("boot391."+n,blob,chain=site),"391 INIT "+n)
    return statuses
