"""XP x64 native dual-page layout for the November 9 Display Control Panel."""
from struct import pack
from images import check,digest
from pebuild import i32
import coff

PIN="1d84611360532a1e690eb7220bceb7ff34d27f209ade964e85ee740a677a0a17"
TABLE=0x316f88

def install(e):
    p=e.p
    check(p.sha==PIN,"display page module input")
    # Cross-check the two native factories, identify GUIDs in the ATL object
    # map and keep scaling controls independent of the second COM object.
    check(p.num(0x4322e0,p.fm)==p.base+0x3158a8 and p.num(0x4322f8,p.fm)==p.base+0x87c4c,"scaling factory")
    check(p.num(0x433230,p.fm)==p.base+0x31a768,"second class")
    check(p.raw(0x87716,7).hex()=="488d9f38030000" and p.raw(0x87750,4).hex()=="c643fc01" and p.raw(0x87760,4).hex()=="4883c318","subpage geometry")
    check(p.raw(0x7f896,4).hex()=="84c07531" and p.raw(0x7f8a8,6).hex()=="41b860000000","setting 0x60 path")
    check(p.raw(0x89289,3).hex()=="488bf2" and p.raw(0x893ab,6).hex()=="0f848d000000","native eligibility guards")
    copy=p.raw(TABLE-8,19*8)
    check(all(TABLE-8+i in e.reloc for i in range(0,len(copy),8)),"table relocations")
    alt=e.put("sidebar.vtable",copy,8,pointers=range(0,len(copy),8))+8
    def stub(key,op,to,ret=b""):
        x=e.here(code=True)
        return e.fn("sidebar."+key,op+i32(to-x-len(op)-4)+ret)
    def getter(key,to):return stub(key,b"\x48\x8d\x05",to,b"\xc3")
    imports=dict(create_native=0x87c4c, native_info=0x876e8,native_route=0x7f7c4,query_setting=0x12dcd4,
        original_table=getter("original",TABLE),alternate_table=getter("alternate",alt),
        allocate=stub("alloc",b"\xff\x25",0x310ee0),release_mem=stub("free",b"\xff\x25",0x310ef0))
    syms=coff.link(e,"control",["sidebar.c"],imports)
    info=syms["page_info"]
    e.ref(TABLE+6*8,0x876e8,info,"native scaling caption")
    # Resolve the one forward method pointer after linking. RTTI and all
    # seventeen remaining slots stay exactly as in the native vtable.
    off=alt-e.robase+6*8
    check(e.ro[off:off+8]==pack("<Q",p.base+0x876e8),"native page info slot")
    e.ro[off:off+8]=pack("<Q",p.base+info)
    start=alt-8-e.robase
    e.allocs["sidebar.vtable"]["sha256"]=digest(e.ro[start:start+len(copy)])
    e.ref(0x433248,0x914b4,syms["create_overscan"],"second COM factory")
    r1=stub("owner.rdi",b"\x48\x89\xfa\xe9",syms["route_panel"])
    r2=stub("owner.rbx",b"\x48\x89\xda\xe9",syms["route_panel"])
    for site in [0x7fb2a,0x7fba6,0x7fc14,0x7fca6,0x7fd56,0x8544c]:
        e.hook(site,b"\xe8"+i32(0x7f7c4-site-5),r2 if site==0x8544c else r1,"instance-aware page routing",True)
    e.edit(0x7f898,b"\x75\x31",b"\x90\x90","retain native radio enumeration")
    e.hook(0x89278,"48895c2408",syms["digital_result"],"connected digital display")
    e.edit(0x893b1,p.raw(0x893b1,8),b"\x31\xdb\xe9"+i32(0x8943e-0x893b8)+b"\x90","admit page only after display checks")
    e.notices["sidebar"]=dict(table=hex(alt),routes=6,child_available=hex(0x37c))
    return syms
