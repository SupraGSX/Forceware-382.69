"""Owned firmware surface and CPU mapping for the PMU 391 protocol."""
from pebuild import assemble
from images import check
import coff
API=dict(xp_first_load=0x8e700,xp_detach_pmu=0x39a020,
         xp_buffer=0x39ae70,xp_describe=0x39ab00,xp_bind=0x39acf0,xp_map=0x184710,
         xp_unmap=0x184920,xp_unbind=0x39ae40,xp_free_description=0x39aaa0,
         xp_destroy_buffer=0x39aa60,xp_fill=0x47890,xp_rail_property=0x2559d0)
def install(e,late):
    guards={0x39aeb4:"ba40000000",0x39ab69:"4c8b4708",0x39ab62:"8b471c",
            0x39ab79:"8b4718",0x39ad23:"4c8b4310",0x39ad27:"488d5330",
            0x39ae40:"488b4138440fb649304c8d4128",0x399a07:"488b91481e0000",
            0x1dca64:"4c8d8f78090000",0x1dcae2:"4c8d8f78090000",0x2559ec:"41b8770000ff",
            0x3999ef:"4c8b82e8090000",0x399aec:"4883c4205fc3",0x39ab8d:"e8de29d0ff"}
    guards.update({0x4bcb3:"85f6752333d2488bcf",0x4bcc1:"85c00f85a0feffff",
                   0x11fcfa:"488d051fa32700488982b8030000",0x39a043:"83ba700a000003",
                   0x39a2d5:"4489a7700a0000",0x46023:"4038ab46090000",0x50552:"4038ae46090000"})
    for pos,v in guards.items():
        check(e.p.raw(pos,len(v)//2).hex()==v,"PMU buffer ABI "+hex(pos))
    slots=e.working("pmu.surfaces",bytes(48*16),64)
    getter=e.fn("pmu.slot_address",assemble("surface391.asm",DEST=e.here(code=True),WHICH=0,TABLE=slots))
    s=coff.link(e,"surface391",["surface391.c"],dict(API,late_ucode=late,pmu_slots=getter))
    e.hook(0x4bcbc,"e83f2a0400",s["pmu_first_load391"],"First-load PMU failure cleanup",True)
    for site in (0x1dca92,0x1dcaff):
        e.hook(site,"ff97d0060000",s["pmu_argv391"],"391 PMU argument block",True)
    c=assemble("surface391.asm",DEST=e.here(code=True),WHICH=1,CLEANUP=s["pmu_cleanup391"])
    e.hook(0x399ae0,"488b5c2430488b7424388bc7",e.fn("pmu.unmap",c,chain=0x399ae0),
           "Release PMU mappings after native teardown")
    e.notices["surface"]=dict(slots=hex(slots),count=16,stride=48,bytes=0x59718)
    return s
