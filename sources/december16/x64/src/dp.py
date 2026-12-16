"""XP AMD64 DisplayPort. Preserve physical AUX and training outcomes."""
from struct import pack
import coff
from pebuild import assemble,i32
from images import check

def mini(e,ref,scaling):
    p=e.p
    pairs=ref.raw(0xcf6a80,96)
    check(p.raw(0x8fc7d0,72)==pairs[:72] and pairs[72:]==pack("<IBBHIIBBHI",7,20,4,0,64,8,30,4,0,128),"DP pair records")
    table=e.put("dp.pairs",pairs,16)
    check(p.raw(0x18f67,24)==bytes.fromhex("8b87f80c00008983f80c00008b87fc0c00008983fc0c0000"),"display architecture and implementation")
    check(p.raw(0x1e6c3,18)==bytes.fromhex("448b86b01500008b5308488bcee8eb4affff"),"adapter handle and native training")
    native=dict(query_pair=scaling["query_pair"],probe_native=0x131c0,aux_native=0x11bd0,parse_native=0x4d0,clear_native=0x38340)
    x=coff.link(e,"dp",["dp-mini.c"],native)
    def stub(key,mode,frame=0):
        return e.fn("dp."+key,assemble("dp.asm",DEST=e.here(code=True),WHICH=mode,PAIRS=table,CAPS=x["extended_caps"]),frame)
    e.hook(0x1cc34,"e807b70100",x["init_query"],"preserve DP preparation request",True)
    start=0x1cca5
    before="418b87342d0000894310418b87302d000089430c"
    # The next native flag-producing call expects RCX to hold the display.
    b=bytes.fromhex("4889da4989f0e8")+i32(x["report_pair"]-start-11)+bytes.fromhex("4c89f9")
    e.edit(start,bytes.fromhex(before),b.ljust(20,b"\x90"),"paired trained rate and lane query")
    e.hook(0x1cf0d,"488b03498906",stub("finish",5),"clear residual DP request",True)
    e.edit(0x12ba0,bytes.fromhex("c74424280c000000"),bytes.fromhex("c74424280f000000"),"read DPCD through byte 14")
    e.hook(0x12bd4,"e8f7d8feff",stub("aux",0,56),"extended receiver bounds",True)
    e.hook(0x187a9,"c78424f804000021436500",stub("defaults",1),"November probe order",True)
    e.edit(0x132de,b"\x83\xf9\x06",b"\x83\xf9\x08","eight link pairs")
    for site in (0x132aa,0x13337,0x133b4):
        check(p.raw(site,3) in (b"\x4c\x8d\x15",b"\x48\x8d\x05"),"training table")
        e.rip(site+3,0x8fc7d0,table,"DP trained pair")
    e.hook(0x1337b,"4c8d154e948e00",stub("training",2),"cap candidate depth during training",True)
    e.hook(0x29e71,"85c9b818000000",stub("admission",3),"cap candidate depth during recalculation",True)
    e.hook(0x1e739,"4183f80a440f45e7",stub("full",4),"normal full training for HBR2 and HBR3",True)

def display(e):
    p=e.p
    def stub(key,mode,chain=None,**args):
        return e.fn("dp."+key,assemble("mode.asm",DEST=e.here(code=True),WHICH=mode,**args),chain=chain)
    check(p.raw(0x4ef05,6).hex()=="ff1585c58000" and p.raw(0x52433,6).hex()=="ff1567908000","display imports")
    check(p.raw(0x50469,5).hex()=="4889442458" and p.raw(0x50466,3).hex()=="488bf0","clock allocation")
    check(p.raw(0x52232,8).hex()=="4889ac2430060000" and p.raw(0x527a1,8).hex()=="488bac2430060000","alternate RBP save")
    io=stub("io",0)
    exports=coff.link(e,"dp-mode",["dp-scaling/dp-policy.c","dp-mode.c"],dict(mode_io=io,native_configure=0x4f330))
    for site,old in [(0x50a16,"e865e4ffff"),(0x5223a,"e841ccffff")]:
        e.hook(site,old,exports["prepare_query"],"prepare an active DP output",True)
    for site,old in [(0x50aa0,"e89be4ffff"),(0x522e7,"e854ccffff")]:
        e.hook(site,old,exports["select_pair"],"preserve a single trained rate and lane count",True)
    e.hook(0x4f469,"83fe0a0f45f0",stub("rate",1),"display mode rate acceptance",True)
    e.hook(0x50a50,"8b8350060000",stub("depth",2,0x50a50,CHOOSE=exports["choose_depth"]),"mode depth")
    e.hook(0x50ab5,"85c07416448b8c248c000000",stub("selection",3,0x50ab5),"reject invalid capacity")
    e.hook(0x522ec,"85c07451448b8c249c000000",stub("alternate",4,0x522ec),"alternate mode rejection and cleanup")
    check(p.raw(0xcc01,5)==bytes.fromhex("e82a270400") and p.raw(0xcbc8,4)==bytes.fromhex("3c077452"),"receiver wake caller")
    e.edit(0xcbe4,bytes.fromhex("450fb6c5"),bytes.fromhex("4183c8ff"),"recover saved lanes after receiver reset")
    check(p.raw(0x218d9,3)==bytes.fromhex("83f801") and p.raw(0x218f4,4)==bytes.fromhex("837f0800"),"SetEDID class gate")
    e.edit(0x218dc,b"\x74\x0a",b"\x74\x16","GeForce SetEDID through native validation")
    return io
