"""Move the AMD64 profile lookup's temporary frame to EngAllocMem.

November 9 uses a pool copy of the x86 profile scratch. AMD64 inlines
two selectors, so keep its exact native body, branch order and returns.
RDI is otherwise unused in that body. Only the base in each memory SIB
changes, leaving every indexed profile and output displacement intact.
"""
from images import digest,check
from pebuild import assemble,i32
from struct import unpack_from

START=0x7cdd80
BODY=0x7cdde2
END=0x7ce15a
EXIT=0x7cdfb5-BODY
RESUME=0x7cdfe5-BODY
SIB=(3,18,32,52,64,87,115,128,136,148,165,173,180,185,193,198,202,210,214,221,
     229,233,244,252,278,290,305,365,370,377,382,387,392,397,402,407,412,417,424,
     428,436,445,518,533,550,558,565,570,578,583,587,595,599,606,614,618,629,637,
     662,674,689,737,742,749,754,759,764,769,774,779,784,789,796,800,808,817,836,
     841,846,864,869)
RIP=(95,322,706)
CALLS=(25,38,121,159,258,439,544,643,811,854)

def install(e):
    p=e.p
    check(digest(p.raw(START,END-START))=="751c3cf5b1a48e6905301fa60cb40ab72e5e655bf0927f725f020451e0ed353b"
        and not any(START<=r<END for r in e.reloc),"profile image")
    entry=e.here(code=True)
    head=assemble("profile.asm",DEST=entry,WHICH=0)
    dest=entry+len(head)
    body=bytearray(p.raw(BODY,END-BODY))
    for pos in SIB:
        check(body[pos]&7==4 and body[pos-1]&7==4,"stack operand")
        body[pos]|=3
    for pos in CALLS+RIP:
        val=unpack_from("<i",body,pos)[0]
        if pos in CALLS:check(body[pos-1]==0xe8,"profile callee")
        else:check(BODY+pos+4+val==0x97a960,"profile list")
        body[pos:pos+4]=i32(BODY+val-dest)
    tail=assemble("profile.asm",DEST=dest+EXIT,WHICH=1)
    check(len(tail)<=RESUME-EXIT,"profile cleanup extent")
    body[EXIT:RESUME]=tail.ljust(RESUME-EXIT,b"\xcc")
    address=e.fn("profile.pool",head+body,32,(3,5,6,7,12))
    e.hook(START,"b898130000",address,"pool-backed profile lookup preserving three native selectors")
    e.notices["profile"]=dict(native_stack=0x1398,new_stack=72,pool=0x1370,operands=len(SIB),body=hex(dest))
