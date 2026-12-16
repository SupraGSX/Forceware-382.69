"""XP x86 November 9 display DLL. Add Pascal B to the native rotation class probe."""
from pathlib import Path
import argparse, struct, hashlib, json, sys
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2]))
from rebuild import require, pe_read, checksum, digest

INPUT = '117268b1c9fa0456b2fe29a3ab566c00cff5b1dbf75444908f410ec3fa803da3'
BASE = 0x10000
PROBE = 0x52ba6
OLD = 0x2ff884
LEGACY = (0xb197,0xb097,0xa197,0xa097,0x9097)
NEW = (0xc197,)+LEGACY

def u(b,p):
    return struct.unpack_from('<I',b,p)[0]

def patch(data):
    require(digest(data)==INPUT,'Expected exact November 9 x86 nv4_disp.dll')
    pe=u(data,60); opt=pe+24
    require(data[pe:pe+4]==b'PE\0\0' and struct.unpack_from('<H',data,pe+4)[0]==0x14c and u(data,opt+28)==BASE,'Incorrect PE')
    first=opt+struct.unpack_from('<H',data,pe+20)[0]
    sections={data[h:h+8].rstrip(b'\0'):h for h in range(first,first+40*struct.unpack_from('<H',data,pe+6)[0],40)}
    require(len(sections)==9,'Section count')
    for h in sections.values():
        require(u(data,h+12)==u(data,h+20),'Expected raw offsets equal to RVAs')
    hdr=sections[b'.rdata']
    size,rva,rawsize,pos=struct.unpack_from('<4I',data,hdr+8)
    require((size,rva,rawsize,pos,u(data,hdr+36))==(0x2a8bc,0x28fe00,0x2a900,0x28fe00,0x48000040),'Read-only section changed')
    require(rva+rawsize==u(data,sections[b'.data']+12) and u(data,opt+32)==0x80,'Section layout')
    target=BASE+rva+size
    require(pe_read(data,OLD,4*len(LEGACY))==struct.pack('<5I', *LEGACY),'Original rotation table changed')
    require(pe_read(data,PROBE,19)==bytes.fromhex('6884f82f006a0568007009885350e8a780feff'),'Unexpected class probe')
    require(pe_read(data,0x2a0bb8,4)==struct.pack('<I',NEW[0]),'Expected Pascal class on general path')
    table=struct.pack('<6I',*NEW)
    require(target%4==0 and size+len(table)<=rawsize and not any(data[pos+size:pos+rawsize]),'Expected isolated raw padding')
    # Keep HIGHLOW at the original PUSH immediate. The table contains class IDs only.
    reloc_start,n=struct.unpack_from('<II',data,opt+96+8*5)
    k=reloc_start; refs=[]
    while k<reloc_start+n:
        page,sz=struct.unpack_from('<II',data,k)
        require(sz>=8 and not sz%2 and k+sz<=reloc_start+n,'Relocation bounds')
        for entry, in struct.iter_unpack('<H',data[k+8:k+sz]):
            if entry>>12==0: continue
            require(entry>>12==3,'Expected HIGHLOW')
            at=page+(entry&4095)
            require(not (rva+size-3<=at<rva+rawsize or target<=u(data,at)<BASE+rva+rawsize),'Unexpected relocation in or to padding')
            if PROBE-3<=BASE+at<PROBE+19: refs.append(BASE+at)
        k+=sz
    require(refs==[PROBE+1],'Class list pointer must be the sole relocation here')
    out=bytearray(data); changes=[]
    def change(p,after,label):
        before=data[p:p+len(after)]
        require(before==out[p:p+len(after)] and len(before)==len(after),'Patch ranges')
        out[p:p+len(after)]=after
        changes.append(dict(field=label,offset=p,before=before.hex(),after=after.hex()))
    change(pos+size,table,'rotation.class_ids')
    change(hdr+8,struct.pack('<I',size+len(table)),'rdata.virtual_size')
    change(PROBE+1-BASE,struct.pack('<I',target),'rotation.class_table')
    change(PROBE+6-BASE,bytes([len(NEW)]),'rotation.class_count')
    change(opt+64,struct.pack('<I',checksum(out,opt+64)),'pe.checksum')
    orig=bytearray(out)
    for c in reversed(changes):
        p=c['offset']; b=bytes.fromhex(c['before']); orig[p:p+len(b)]=b
    require(orig==data and len(out)==len(data) and u(out,opt+64)==checksum(out,opt+64),'Unexpected delta')
    return bytes(out),dict(input=INPUT,output=digest(out),probe_va=hex(PROBE),new_va=hex(target),classes=[hex(x) for x in NEW],changes=changes)

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('source',type=Path)
    a.add_argument('out',type=Path)
    args=a.parse_args()
    image,desc=patch(args.source.read_bytes())
    args.out.mkdir(exist_ok=True,parents=True)
    dst=args.out/'nv4_disp.dll'
    require(dst.resolve()!=args.source.resolve() and (not dst.exists() or dst.read_bytes()==image),'Refuse to replace another image')
    dst.write_bytes(image)
    (args.out/'rotation.json').write_text(json.dumps(desc,indent=2)+'\n')
    print(json.dumps(desc))
