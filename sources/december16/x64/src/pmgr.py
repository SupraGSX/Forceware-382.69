"""Port the retained November PMGR methods to the XP AMD64 host layout."""
from struct import pack
from images import check
from pebuild import assemble
import coff

def install(e,getter):
    p=e.p
    owner=e.put("pmgr.provider",pack("<Q",p.base+getter),8,pointers=[0])
    def emit(label,mode):
        return e.fn("pmgr."+label,assemble("pmgr.asm",DEST=e.here(code=True),OWNER=owner,WHICH=mode))
    check(p.raw(0x4a2ba5,7).hex()=="8b842480000000" and p.raw(0x4a2bb3,6).hex()=="80e22080fa20","type 11 flags")
    check(p.raw(0x49edbb,11).hex()=="888344020000e87aa4f3ff","type 11 constructor")
    e.hook(0x4a2bac,"4d8b8fb81e0000",emit("parse",0),"391 type 11 BIOS flag",True)
    e.hook(0x49edb4,"0fb68744020000",emit("construct",1),"391 type 11 policy flag",True)
    return coff.link(e,"pmgr",["power-policy.c"],{})
