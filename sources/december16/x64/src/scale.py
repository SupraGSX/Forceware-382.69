"""Reuse native timing selection with the verified seventh-argument limit."""
from pathlib import Path
from struct import pack,unpack
from pebuild import i32,assemble
from images import digest,check
import coff

NATIVE=0x50d9b0
END=0x50dd84
LIMIT_SHA="efebf20f398892e7a3d44491af51dfc5d0d9767ce48ecdca1eb26e63ced615cf"
FILES={
 "dp-scaling/dp-policy.c":"f28a77118b93b669bdb682d62f3cb84f6faeb9c5ffbc6823a778f65eefd3737d",
 "dp-scaling/selector.c":"639439eacc35d88ed757aaa9090dbc97dfba88fbcca12d959051c572815f306d",
 "dp-startup/query-policy.c":"cdaacdb59b8dcb476d5f3473c98a613d5b9100673473b2a3716ce329b9964237",
 "hdmi-scaling/selector.c":"627392b164811c083a6ea87fa4dd838ca77c67d32412062c2822acf0811b473b",
 "hdmi-scaling/sink.c":"6d525a9ca62e31426f0f96f0b6174643eaa17f2407c4e623bfcf5a5aceb3de1a",
}
def variable_cap(e):
    # The complete native function has only local branches, no RIP-relative
    # loads, no calls, and no base fixups. Keep all branch destinations.
    p=e.p
    raw=bytearray(p.raw(NATIVE,END-NATIVE))
    check(digest(raw)==LIMIT_SHA and not any(NATIVE<=r<END for r in e.reloc),"native scaling routine")
    where=e.here(code=True)
    delta=where-NATIVE
    pieces=[]
    for mode,(a,b) in enumerate([(0x50dc14,0x50dc1c),(0x50dc95,0x50dcb1),(0x50dcbd,0x50dcc4)]):
        start=where+len(raw)
        part=assemble("scale.asm",DEST=start,RETURN=b+delta,WHICH=mode)
        pieces.append((a,start,len(part)))
        raw[a-NATIVE:b-NATIVE]=b"\xe9"+i32(start-(a+delta)-5)+b"\x90"*(b-a-5)
        raw.extend(part)
    check(e.fn("scale.native_cap",bytes(raw))==where,"placement")
    # This compiler split the prologue into three segments. Duplicate each
    # chained unwind row, redirecting its parent to the newly placed copy.
    mapped={}
    for row in e.oldrf:
        a,b,u=row
        if not NATIVE<=a<END:continue
        kind,pro,slots,frame=p.raw(u,4)
        check(kind in (1,33) and frame==0 and b<=END,"timing unwind")
        n=4+((slots+1)//2)*4
        info=p.raw(u,n)
        if kind==33:
            parent=unpack("<III",p.raw(u+n,12))
            info+=pack("<III",*mapped[parent])
        e.runtime("scale."+hex(a),a+delta,b-a,info)
        mapped[row]=e.rf[-1]
    check(len(mapped)==5 and sum(b-a for a,b,u in mapped)==END-NATIVE,"timing function extent")
    for a,start,n in pieces:
        parent=next(new for (x,y,u),new in mapped.items() if x<=a<y)
        e.runtime("scale.cap."+hex(a),start,n,b"\x21\0\0\0"+pack("<III",*parent))
    return where

def install(e):
    base=Path(__file__).resolve().with_name("c")
    for f,pin in FILES.items():check(digest((base/f).read_bytes())==pin,f)
    native=dict(native_cap=variable_cap(e),native_original=NATIVE,native_hdmi=0x1c000)
    sources=["hdmi-scaling/selector.c","dp-scaling/selector.c","dp-startup/query-policy.c"]
    exports=coff.link(e,"scaling",sources,native,previous_selector="output_selector")
    for site,old in [(0x2e1c2,"e8e9f74d00"),(0x994f27,"e8848ab7ff")]:
        e.hook(site,old,exports["dp_output_selector"],"bounded HDMI and DP timing preference",True)
    return exports
