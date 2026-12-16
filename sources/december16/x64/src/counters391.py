"""Legacy bus notifications and performance monitor counters."""
import coff
from pebuild import i32
from images import check

SITES=(
    (0x39b711,"ff9740030000","buffer391"),(0x39ba47,"ff9740030000","buffer391"),
    (0x3b4513,"ff9648030000","bus391"),
    (0x3bb91f,"ff9340030000","perf_load391"),(0x3bba38,"ff9340030000","perf_load391"),
    (0x4b63e0,"ff9340030000","perfmon391"),(0x4b64f0,"ff9640030000","perfmon391"),
    (0x4b685d,"ff9340030000","perfmon391"),(0x4b6a8d,"ff9340030000","perfmon391"))
def install(e,rpc):
    for addr,x in {0x39b667:"488b9a800a0000",0x39b9ab:"488d87900a0000",0x39b9df:"c744245c20000000",0x4b635a:"0fb6833c0b0000",0x4b67fc:"0fb6833c0b0000",0x3b44a3:"c68424840000000a",
        0x3b4506:"c744242801000000",0x3bb8c2:"c640b01a",0x3bb90e:"c744242801000000",
        0x3bba27:"c744242801000000",0x4b675f:"e82c11b9ff",0x4b6ab6:"ff9360030000"}.items():
        check(e.p.raw(addr,len(x)//2).hex()==x,"PMC owner "+hex(addr))
    entry=0x4b6520
    before=bytes.fromhex("4883ec3883bafc0a000000")
    check(e.p.raw(0x4b653a,7)==bytes.fromhex("0fb6823c0b0000"),"native counter count")
    start=e.here(code=True)
    preserved=e.fn("counter.dmem",before+b"\xe9"+i32(entry-start-5),0x38)
    code=coff.link(e,"counters391",["counters391.c","buffer391.c"],dict(rpc,xp_perfmon_read=preserved))
    e.hook(entry,before,code["perfmon_read391"],"391 synchronous counter read")
    for site,old,func in SITES:
        e.hook(site,old,code[func],"11-9 "+func,True)
