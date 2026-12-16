"""Checked PE extension writer for pinned XP driver inputs. All addresses are RVAs."""
import calendar, datetime, subprocess, tempfile, sys, re
from array import array
from collections import defaultdict
from struct import pack, unpack_from, iter_unpack
from pathlib import Path
from images import PE, digest, check

def up(v, unit):
    check(unit>0 and not unit&(unit-1), "alignment")
    return (v+unit-1)&-unit

def u32(x): return pack("<I",x)
def i32(x): return pack("<i",x)

def timestamp(d):
    return int(datetime.datetime.combine(d,datetime.time(12),datetime.timezone.utc).timestamp())

def checksum(data, pos):
    check(not pos%2,"unaligned checksum")
    a=array("H",data if len(data)%2==0 else data+b"\0")
    if sys.byteorder!="little": a.byteswap()
    a[pos//2]=a[pos//2+1]=0
    s=sum(a)
    while s>>16: s=(s&65535)+(s>>16)
    return s+len(data)

def assemble(file, **params):
    with tempfile.TemporaryDirectory() as d:
        out=Path(d)/"code"
        args=["nasm","-f","bin","-Werror","-o",str(out)]
        args+=[f"-D{k}={v}" for k,v in params.items()]
        subprocess.run(args+[str(Path(__file__).with_name(file))],check=True)
        return out.read_bytes()

def push_bytes(r):
    check(r in (3,5,6,7,12,13,14,15),"nonvolatile register")
    return (b"\x41" if r>=8 else b"")+bytes([0x50+(r&7)])

def alloc_info(size, pushes=()):
    check(size in range(8,121,8),"prologue encoding")
    n=len(pushes)
    offsets=[]
    pos=0
    for reg in pushes:
        pos+=len(push_bytes(reg))
        offsets.append((pos,reg))
    pro=pos+4
    data=bytes([1,pro,n+1,0,pro,((size//8-1)<<4)|2])
    for end,reg in reversed(offsets): data+=bytes([end,reg<<4])
    return data.ljust(up(len(data),4),b"\0")

def reloc_blob(addrs, kind):
    grouped=defaultdict(list)
    for x in sorted(addrs):
        grouped[x&-4096].append((kind<<12)|(x&4095))
    out=bytearray()
    for page,vals in sorted(grouped.items()):
        if len(vals)&1:vals.append(0)
        out.extend(pack("<II"+"H"*len(vals),page,8+len(vals)*2,*vals))
    return bytes(out)

class Editor:
    def __init__(self, name,p,hash_in,day,tx_size=4096,work_size=0):
        check(p.sha==hash_in, f"wrong source {name} {p.sha}")
        self.p,self.name,self.day=p,name,day
        self.pe=p.num(60)
        self.op=self.pe+24
        self.dir=self.op+(112 if p.ptr==8 else 96)
        self.st=self.op+p.num(self.pe+20,"<H")+len(p.sections)*40
        self.sa,self.fa=p.align
        self.irq=name.lower() in ("nv4_mini.sys","nv4_disp.dll")
        end=max(o+n for _,_,n,o,_,_ in p.sections)
        check(end%self.fa==p.size%self.sa==0,"PE alignment")
        if self.sa<4096:
            check(self.sa==self.fa and end==p.size and all(r==o or not n for _,r,n,o,_,_ in p.sections),"subpage image")
        self.b=bytearray(p.b[:end])
        self.oldend=end
        self.edits=[]
        self.allocs={}
        self.spans=[]
        self.tx=bytearray()
        self.ro=bytearray()
        self.base=up(p.size,max(4096,self.sa))
        self.cap=up(tx_size,max(4096,self.sa))
        self.workbase=self.base+self.cap
        self.work=bytearray(up(work_size,4096))
        self.robase=self.workbase+len(self.work)
        self.workend=0
        self.totals=defaultdict(int)
        self.reloc=dict(p.relocs())
        self.kind=10 if p.ptr==8 else 3
        check(all(v==self.kind for v in self.reloc.values()),"unexpected relocation type")
        self.removed=set()
        self.added=set()
        self.rf=[]
        self.oldrf=list(iter_unpack("<III",p.raw(*p.dirs[3]))) if p.ptr==8 and p.dirs[3][1] else []
        self.notices={}
        off,n=p.dirs[4]
        if off:
            check(off==end and off+n==len(p.b) and unpack_from("<IHH",p.b,off)==(n,512,2),"unknown overlay")
            self.notices["removed_cert"]=dict(size=n,sha256=digest(p.b[off:]))
            self.directory(4,0,0)
        else:check(end==len(p.b) and not n,"overlay")
        self.edit(self.pe+8,p.raw(self.pe+8,4),u32(timestamp(day)),"dated COFF image")

    def directory(self,index,a,n):
        self.edit(self.dir+8*index,pack("<II",*self.p.dirs[index]),pack("<II",a,n),f"directory {index}")

    def edit(self,rva,old,new,reason):
        check(len(old)==len(new) and len(new), "length "+reason)
        off=self.p.off(rva,len(old))
        check(self.p.raw(rva,len(old))==self.b[off:off+len(old)]==old, f"unexpected bytes {reason} {rva:X}")
        if old==new:return
        check(not any(a<off+len(old) and b>off for a,b in self.spans), f"overlap {reason}")
        self.spans.append((off,off+len(old)))
        self.edits.append(dict(rva=hex(rva),offset=off,why=reason,before=old.hex(),after=new.hex()))
        self.b[off:off+len(old)]=new

    def ref(self,site,expect,target,why):
        check(site in self.reloc,"unrelocated pointer")
        self.edit(site,pack(self.p.fm,self.p.base+expect),pack(self.p.fm,self.p.base+target),why)

    def rip(self,site,expect,target,why):
        self.edit(site,i32(expect-site-4),i32(target-site-4),why)

    def hook(self,site,expect,dest,why,call=False):
        if isinstance(expect,str):expect=bytes.fromhex(expect)
        n=len(expect)
        check(n>=5,"short branch")
        for loc in range(site-self.p.ptr+1,site+n):
            if loc in self.reloc:check(loc in self.removed,"residual relocation")
        self.edit(site,expect,(b"\xe8" if call else b"\xe9")+i32(dest-site-5)+b"\x90"*(n-5),why)

    def unrelocate(self,loc):
        check(loc in self.reloc and loc not in self.removed,"missing fixup")
        a,n=self.p.dirs[5]
        while n>0:
            page=self.p.num(a)
            sz=self.p.num(a+4)
            if page==loc&-4096:
                word=pack("<H",(self.kind<<12)|(loc&4095))
                for site in range(a+8,a+sz,2):
                    if self.p.raw(site,2)==word:
                        self.edit(site,word,b"\0\0","retired relocation at "+hex(loc))
                        self.removed.add(loc)
                        return
            a+=sz
            n-=sz
        raise ValueError("fixup not found")

    def here(self,unit=16,code=False):
        a,v=(self.base,self.tx) if code else (self.robase,self.ro)
        return up(a+len(v),unit)

    def put(self,key,b,unit=16,code=False,pointers=()):
        check(b and key not in self.allocs,"name or data "+key)
        a,v=(self.base,self.tx) if code else (self.robase,self.ro)
        start=self.here(unit,code)
        v.extend((b"\xcc" if code else b"\0")*(start-a-len(v)))
        v.extend(b)
        self.allocs[key]=dict(rva=hex(start),length=len(b),sha256=digest(b),kind="code" if code else "read")
        for j in pointers:
            check(0<=j<=len(b)-self.p.ptr and start+j not in self.added and not code,"new reference")
            self.added.add(start+j)
        return start

    def working(self,key,b,unit=64):
        pos=up(self.workend,unit)
        check(key not in self.allocs and pos+len(b)<=len(self.work),"working storage")
        self.work[pos:pos+len(b)]=b
        self.workend=pos+len(b)
        start=self.workbase+pos
        self.allocs[key]=dict(rva=hex(start),length=len(b),sha256=digest(b),kind="work")
        return start

    def fn(self,key,b,alloc=0,pushes=(),chain=None):
        x=self.put(key,b,code=True)
        if alloc:
            check(self.p.ptr==8 and not chain,"unexpected frame")
            prologue=b"".join(push_bytes(r) for r in pushes)+bytes([0x48,0x83,0xec,alloc])
            check(b.startswith(prologue),f"prologue mismatch for {key}")
            self.runtime(key,x,len(b),alloc_info(alloc,pushes))
        elif chain:
            # Chained unwind info for an inline continuation of a native stack frame.
            check(self.p.ptr==8,"no x86 chaining")
            old=next(row for row in self.oldrf if row[0]<=chain<row[1])
            flag,pro,count,frame=self.p.raw(old[2],4)
            check(flag in (1,33) and chain>=old[0]+pro,"unexpected original handler or prologue")
            self.runtime(key,x,len(b),bytes([0x21,0,0,frame])+pack("<III",*old))
        return x

    def runtime(self,key,x,n,ui):
        where=self.put("unwind."+key,ui,4)
        self.rf.append((x,x+n,where))

    def versions(self):
        p=self.p
        r,n=p.dirs[2]
        data=p.raw(r,n)
        marker=bytes.fromhex("bd04effe 00000100 0e000600 e11a0d00 0e000600 e11a0d00")
        if self.name.startswith(("nvopencl","nvcuda")):
            # The fixed product value in these libraries is independent of the displayed version.
            marker=marker[:16]+bytes.fromhex("0300060000408025")
        check(data.count(marker)==1,"resource fixed version")
        old=marker[8:]
        self.edit(r+data.index(marker)+8,old,old.replace(pack("<H",6881),pack("<H",8269)),"fixed file and product version")
        for s,t in [("6.14.13.6881","6.14.13.8269"),("368.81","382.69")]:
            before=s.encode("utf-16le")
            if s.startswith("6."):check(data.count(before)==2,"version strings")
            for m in re.finditer(re.escape(before),data):
                self.edit(r+m.start(),before,t.encode("utf-16le"),"public resource "+s)
        month=calendar.month_abbr[self.day.month]
        for enc in ("ascii","utf-16le"):
            new=f"{month} {self.day.day:2d} {self.day.year:04d}".encode(enc)
            original="Jul 10 2016".encode(enc)
            for pos in p.refs(original):self.edit(pos,original,new,"display build date")

    def section(self,index,name,rva,content,flags):
        o=len(self.b)
        vs=len(content)
        n=up(vs,self.fa)
        pos=self.st+40*index
        check(pos+40<=self.p.header and (self.sa>=4096 or o==rva),"section space")
        old=self.p.raw(pos,40)
        check(old==bytes(40) or (index==-1 and old.startswith(b".reloc\0\0")),"unexpected header")
        self.edit(pos,old,pack("<8sIIIIIIHHI",name,vs,rva,n,o,0,0,0,0,flags),"new "+name.decode())
        self.b.extend(content)
        self.b.extend(bytes(n-vs))
        k=self.op+(4 if flags&32 else 8)
        self.totals[k]+=n
        return rva+up(vs,self.sa)

    def finish(self):
        p=self.p
        if self.rf:
            rows=sorted(self.rf)
            check(self.oldrf and self.oldrf[-1][1]<=rows[0][0],"runtime entries")
            table=p.raw(*p.dirs[3])+b"".join(pack("<III",*r) for r in rows)
            self.directory(3,self.put("runtime.directory",table,4),len(table))
        if self.added:
            check(not self.removed,"unexpected relocation rewrite")
            start,n=p.dirs[5]
            check(min(self.added)&-4096>max(self.reloc),"old relocation page")
            rdata=p.raw(start,n)+reloc_blob(self.added,self.kind)
            self.directory(5,self.put("base.relocations",rdata,4),len(rdata))
        if self.tx or self.ro:
            check(0<len(self.tx)<=self.cap,"code length")
            keep=0x08000000 if self.irq else 0
            payload=b"\xcc"*(self.base-p.size)+self.tx
            if self.ro:payload=payload.ljust(self.workbase-p.size,b"\xcc")
            first=0
            if self.work:
                # XP's compact SYS has only two free COFF headers. Keep the bytes
                # of the two adjacent discardable inputs intact. Map them together
                # and use the freed header after moving the relocation directory.
                rs,rr=p.sections[-2:]
                check(self.name=="nv4_mini.sys" and self.added and self.workend>0,"working page scope")
                check(rs[0]==".rsrc" and rr[0]==".reloc" and rs[-1]==rr[-1]==0x42000040,"input flags")
                check(rs[1]+rs[2]==rr[1] and rs[3]+rs[2]==rr[3] and rr[1]+rr[2]==p.size,"adjacency")
                pos=self.st-80
                self.edit(pos+8,u32(rs[4]),u32(rs[2]+rr[4]),"extend discardable storage")
                self.edit(pos+16,u32(rs[2]),u32(rs[2]+rr[2]),"cover retired relocation bytes")
                first=-1
            end=self.section(first,b".x64tx",p.size,payload,0x60000020|keep)
            if self.work:
                check(end==self.workbase and end%4096==0,"page boundary")
                end=self.section(0,b".x64rw",end,self.work,0xc0000040|keep)
            if self.ro:
                check(end==self.robase,"code block")
                end=self.section(1,b".x64rd",end,self.ro,0x40000040|keep)
            for k,n in self.totals.items():
                old=p.num(k)
                self.edit(k,u32(old),u32(old+n),"section total")
            self.edit(self.op+56,u32(p.size),u32(end),"image bytes")
            ns=len(p.sections)
            self.edit(self.pe+6,pack("<H",ns),pack("<H",ns+1+int(bool(self.ro))),"section count")
        pos=self.op+64
        self.edit(pos,p.raw(pos,4),u32(checksum(self.b,pos)),"Windows checksum")
        out=PE(bytes(self.b))
        check(out.dirs[4]==(0,0) and checksum(out.b,pos)==out.num(pos),"checksum")
        check((set(self.reloc)-self.removed)|self.added=={a for a,t in out.relocs()},"fixup set")
        for name,row in self.allocs.items():
            check(digest(out.raw(int(row['rva'],16),row['length']))==row["sha256"],"section data "+name)
        restored=bytearray(out.b[:self.oldend])
        for e in reversed(self.edits):
            o=e["offset"]
            before=bytes.fromhex(e["before"])
            check(restored[o:o+len(before)].hex()==e["after"],"restore")
            restored[o:o+len(before)]=before
        check(digest(restored+p.b[self.oldend:])==p.sha,"unrecorded modification")
        self.notices.update(sha256=out.sha,stock=p.sha,size=len(out.b),base=hex(p.base),
           image_bytes=out.size,header_edits_and_hooks=self.edits,sections=self.allocs,
           stock_raw_end=self.oldend,reloc_added=len(self.added),reloc_removed=sorted(self.removed),
           runtime_added=len(self.rf),checksum=hex(out.num(pos)),file=self.name)
        return out,self.notices
