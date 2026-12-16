"""Issue 34. Extend only XP AMD64's rotation class search, using a RIP-relative table."""
from struct import pack
from images import PE,check,digest
from pebuild import checksum

BEFORE="24fa48e85c0560ba7449afcb9ffc7e21ea94b443176a2210271992ca8f518797"
LEGACY=(0xb197,0xb097,0xa197,0xa097,0x9097)
ORDER=(0xc197,*LEGACY)
PROBE=0x585cd
OLD=0x953c18
TABLE=0x93afbc
def patch(data):
    check(digest(data)==BEFORE,"unexpected XP x64 display DLL")
    p=PE(data)
    opt=p.num(60)+24
    check(p.ptr==8 and p.base==0x10000 and p.align==(128,128),"PE32+ alignment")
    check(p.num(opt+64)==checksum(data,opt+64),"source checksum")
    check(p.sections[2]==('.rdata',0x85b480,0xdfb80,0x85b480,0xdfb3c,0x48000040),"read-only section")
    name,r,raw,f,vs,flags=p.sections[2]
    hdr=opt+p.num(opt-4,'<H')+40*2
    check(data[hdr:hdr+6]==b'.rdata' and p.num(hdr+8)==vs,"section header")
    check(TABLE==r+vs and TABLE%4==0 and r+raw==p.sections[3][1],"section extent")
    table=pack('<6I',*ORDER)
    check(vs+len(table)<=raw and not any(p.raw(TABLE,raw-vs)),"occupied padding")
    check(p.raw(OLD,20)==pack('<5I',*LEGACY) and p.num(0x85c2f0)==ORDER[0],"class lists")
    probe=bytes.fromhex("488d0544b68f0041b9007009884533c04889442428c744242005000000e80168feff")
    check(p.raw(PROBE,len(probe))==probe and PROBE+7+p.num(PROBE+3,'<i')==OLD,"rotation LEA")
    check(PROBE+len(probe)+p.num(PROBE+30,'<i')==0x3edf0,"class matcher")
    for a,k in p.relocs():
        check(k==10 and not (TABLE-7<=a<r+raw or PROBE-7<=a<PROBE+len(probe)),"unexpected relocation")
        check(not TABLE<=p.num(a,'<Q')-p.base<r+raw,"pointer to padding")
    out=bytearray(data)
    changes=[]
    def edit(offset,value,field):
        before=data[offset:offset+len(value)]
        check(len(before)==len(value) and before==out[offset:offset+len(value)],field)
        out[offset:offset+len(value)]=value
        changes.append(dict(field=field,file_offset=hex(offset),before=before.hex(),after=value.hex()))
    edit(p.off(TABLE,len(table)),table,"rotation classes")
    edit(hdr+8,pack('<I',vs+len(table)),".rdata virtual size")
    edit(p.off(PROBE+3),pack('<i',TABLE-(PROBE+7)),"rotation LEA displacement")
    edit(p.off(PROBE+25),pack('<I',len(ORDER)),"rotation count")
    edit(opt+64,pack('<I',checksum(out,opt+64)),"PE checksum")
    b=bytes(out)
    q=PE(b)
    check(q.dirs==p.dirs and q.size==p.size and q.num(opt+64)==checksum(b,opt+64),"image integrity")
    check(q.num(PROBE+25)==6 and PROBE+7+q.num(PROBE+3,'<i')==TABLE,"updated arguments")
    check(q.raw(TABLE,24)==table and q.raw(OLD,20)==p.raw(OLD,20),"tables")
    for c in reversed(changes):
        offset=int(c["file_offset"],16)
        orig=bytes.fromhex(c["before"])
        out[offset:offset+len(orig)]=orig
    check(out==data,"inverse check")
    return b,dict(source=BEFORE,output=digest(b),probe_rva=hex(PROBE),table_rva=hex(TABLE),
                  classes=list(map(hex,ORDER)),changes=changes)
