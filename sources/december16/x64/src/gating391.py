"""Clock-gating tables in XP x64 descriptors with relocatable pointers."""
from struct import pack
import coff
from images import check,digest
from pebuild import assemble

GROUPS=(
    (0x400000,0x104bea8,53,8,"5d8a0ac781c2409e2d767c103a63697a672873e6ff498ee4011e5b7dcdd3c55c"),
    (0x104000,0x104c050,1,12,"6436dcb7d58e829cd865553b12a0cf3653afd22f85969f7ab8de5b0b74f0f199"),
    (0x2000,0x104c05c,1,12,"69a8c54125c79d50fe8208f66fa24832bf24d535dc57d31235255606b2dc6591"),
    (0x400000,0x104c068,52,12,"b506164d28e6c283720687835b4480432fcb77a86ab9f7450248fb4cd22b83e3"),
    (0x1b0000,0x104c2d8,6,12,"a7606654f0b697de63357e2987ccc1b3ac9ea0e4168b8b9e5de8d5536725425f"))

def install(e,src):
    for r,h in {0x249c0b:"4883c118",0x249c20:"498b4cd008",0x249c28:"418b44d010",
                0x3297a9:"ff9020070000",0x3297d6:"e82504f2ff"}.items():
        check(e.p.raw(r,len(h)//2).hex()==h,"clock-gating layout")
    data=b""
    for i,(base,addr,n,stride,sha) in enumerate(GROUPS):
        b=src.raw(addr,n*stride)
        check(digest(b)==sha,"clock-gating payload")
        ptr=e.put("gate."+str(i),b)
        data+=pack("<I4xQI4x",base,e.p.base+ptr,n)
    t=e.put("gate.tables",data,pointers=range(8,len(data),24))
    getter=e.fn("gate.get",assemble("late.asm",WHICH=7,DEST=e.here(code=True),DATA=t))
    return coff.link(e,"gating391",["gating391.c"],dict(gate_tables=getter,xp_blcg=0x3297c0,
                     xp_slcg=0x329790,xp_block_lookup=0x249c00))
