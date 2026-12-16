"""Hardware-free comparison of the released x86 policy paths and both x64 clients."""
from itertools import product
from struct import pack,unpack
import unicorn as uc
from unicorn import x86_const as r
from dp_cases import Local
from link_cases import cdecl
from images import check

class Policy(Local):
    def __init__(self,p,moved,ref=False):
        super().__init__(p,moved)
        self.ref=ref
        self.buf=self.mem+0x8000
        self.out=self.mem+0x6000
        self.dev=self.mem+0x500
        self.pc=self.mem+0x18000
        self.fp=r.UC_X86_REG_RBP if self.wide else r.UC_X86_REG_EBP
        self.pointers=(0x36b560,0x36a5d0) if self.wide else (0x2dc408,0x2dbc40)
        # Exercise the vendored export, including the true key-to-pointer
        # association, instead of inferring it from adjacent DWORDs.
        t=p.dirs[0][0]
        entries={p.string(p.num(p.num(t+32)+4*j)):p.num(p.num(t+28)+4*p.num(p.num(t+36)+j*2,"<H"))
                 for j in range(p.num(t+24))}
        lookup=entries[b"nvapi_QueryInterface"]
        self.entries=[]
        for k,expected in zip((0x465f9bcf,0xc16c7e2c),self.pointers):
            value=cdecl(self,lookup,k)
            check(value==self.ptr(self.base+expected),"public voltage binding")
            self.entries.append(value-self.base)
        for k,a,b,c in [(0x2ddfb66e,0xfa690,0xfa660,0x10c9a0),
                        (0xd8265d24,0x102360,0x102330,0x115300),
                        (0xedcf624e,0x102860,0x102840,0x115830),
                        (0x00d57b3b,0x1291c0,0x129180,0x140090),
                        (0x8d877b8f,0x129bb0,0x129b70,0x140ac0)]:
            check(cdecl(self,lookup,k)==self.base+(c if self.wide else a if ref else b),"dependency lookup")
        self.routes=(0x14269b,0x142c0a,0x1474bf,0x1478ae) if self.wide else (
            (0x12b6bb,0x12bbcb,0x130125,0x130525) if ref else (0x12b67b,0x12bb8b,0x1300d5,0x1304d5))
        for old,wow,native,func,n in [(0x12f6f0,0x12f6a0,0x146aa0,self.old,2),(0xc1600,0xc15c0,0xd2090,self.old,2),
                (0x1291c0,0x129180,0x140090,self.info,2),(0x129bb0,0x129b70,0x140ac0,self.status,2),
                (0xfa690,0xfa660,0x10c9a0,self.pci,5),(0x195eb0,0x195e70,0x1baa20,self.os,0),
                (0x102360,0x102330,0x115300,self.arch,2)]:
            self.route(native if self.wide else old if ref else wow,func,n)
        for i,(slot,func,n) in enumerate([(0x2cb250 if self.wide else 0x296128,self.alloc,2),
                                          (0x2cb260 if self.wide else 0x296130,self.free,1)]):
            a=self.mem+0x17000+i*16
            self.w(a,b"\xcc")
            self.w(self.base+slot,pack(self.p.fm,a))
            self.route(a-self.base,func,n,True)
    def route(self,site,func,n,std=False):
        if self.wide:return self.hook(site,func,n)
        def run(u,a,z,unused):
            sp=self.rr(self.sp)
            ret=self.i(sp)
            v=func(*unpack("<"+"I"*n,self.r(sp+4,4*n)))
            self.rw(self.ax,(v or 0)&0xffffffff)
            self.rw(self.sp,sp+4+(n*4 if std else 0))
            self.rw(self.ip,ret)
        self.u.hook_add(uc.UC_HOOK_CODE,run,begin=self.base+site,end=self.base+site)
    def os(self):
        self.events.append("os")
        return self.native
    def arch(self,g,out):
        self.events.append("arch")
        check(g==self.dev and self.r(out,16)==pack("<4I",0x10010,0,0,0),"NVAPI architecture request")
        self.w(out+4,pack("<II",self.family,self.impl))
        return self.error
    def old(self,g,out):
        self.events.append("native")
        check(out==self.output and g==self.handle,"NVAPI original arguments")
        return self.rc&0xffffffff
    def pci(self,g,pci,sub,rev,ext):
        self.events.append("pci")
        check(g==self.dev,"NVAPI PCI device")
        self.d(pci,self.id<<16|0x10de)
        self.d(ext,self.id+int(self.error=="mismatch"))
        return int(self.error=="pci")
    def alloc(self,flags,n):
        self.events.append("alloc")
        check((flags,n)==(64,0x2480) and not self.live,"NVAPI policy size")
        self.live=self.error!="allocate"
        return self.buf if self.live else 0
    def free(self,b):
        self.events.append("free")
        check(b==self.buf and self.live,"NVAPI policy free")
        self.live=False
        return 0
    def info(self,g,b):
        self.events.append("info")
        check(self.live and b==self.buf and g==self.dev and self.i(b)==0x1114c,"NVAPI policy info")
        self.d(b+4,self.mask)
        self.w(b+8,bytes([self.index]))
        return int(self.error=="info")
    def status(self,g,b):
        self.events.append("status")
        check(self.live and b==self.buf+0x1200 and g==self.dev and self.i(b)==0x11248 and self.i(b+4)==self.mask,
              "NVAPI policy status")
        if self.error=="mask":self.d(b+4,self.mask^1)
        self.d(b+0x48+0x90*self.index,int(self.error=="invalid"))
        self.d(b+0x4c+0x90*self.index,981250)
        return int(self.error=="status")
    def query(self,legacy,device,rc,error,index=1,mask=2):
        self.live=False
        self.rc=rc
        self.id=device
        self.error=error
        self.index,self.mask=index,mask
        self.output=self.out if error!="no-output" else 0
        self.handle=self.dev if error!="no-gpu" else 0
        self.events=[]
        self.w(self.buf,bytes(0x2480))
        self.w(self.out-8,b"\x61"*168)
        version=(0x1008c if legacy else 0x1004c)+int(error=="version")
        self.w(self.out,pack("<5I",version,0,int(error!="type"),int(error=="count"),int(error=="reading")))
        site=self.entries[legacy]
        ret=cdecl(self,site,self.handle,self.output)
        check(not self.live,"NVAPI policy leak")
        return ret&0xffffffff,self.events,self.r(self.out-8,168)
    def gate(self,site,native,family,impl,err):
        self.native,self.family,self.impl,self.error=native,family,impl,err
        self.events=[]
        here=self.routes[site]
        check(self.p.raw(here,1)==b"\xe8","NVAPI gate")
        dest=here+5+self.p.num(here+1,"<i")
        self.rw(self.fp,self.pc)
        if self.wide:
            for reg in (r.UC_X86_REG_RDI,r.UC_X86_REG_RBX,r.UC_X86_REG_R12):self.rw(reg,self.dev+8)
            self.rw((r.UC_X86_REG_RDI,r.UC_X86_REG_RBX,r.UC_X86_REG_R12,r.UC_X86_REG_R12)[site],self.dev)
        else:self.d(self.pc+8,self.dev)
        return self.call(dest)&255,self.events
    def topo(self,a,b,c,hide,count):
        self.w(self.out-16,b"\xab"*104)
        self.d(self.out,0x10048)
        self.w(self.out+4,bytes([count]))
        self.w(self.buf+0x9bd,bytes([hide]))
        self.w(self.buf+0x9c5,bytes([a,b,c]))
        before=self.r(self.out-16,104)
        applies=(a,b,c,hide)==(0x47,0x31,7,1)
        if self.wide:
            site=0x115e7f
            end=0x1165bf if applies else (0x115f29 if count else 0x115e94)
            sp=self.frame(rbx=self.out,r12=self.buf,rax=0)
        else:
            site=0x102e61 if self.ref else 0x102e41
            end=(0x103402 if applies else 0x102ed6 if count else 0x102e4e)+(32 if self.ref else 0)
            self.frame(ebp=self.pc)
            self.d(self.pc-0x34,self.out)
            self.d(self.pc-0x38,self.buf)
        self.step(site,end)
        if self.wide:check(self.i(sp+0x68)==0,"topology native return")
        after=self.r(self.out-16,104)
        check(after==(before[:20]+bytes(68)+before[88:] if applies else before),"APIs must agree on empty telemetry")
        return after

def compare(ref,native,wow,moved):
    cpus=[Policy(ref,moved,True),Policy(native,moved),Policy(wow,moved)]
    def equal(fn,row):
        a,b,c=[getattr(cpu,fn)(*row) for cpu in cpus]
        check(a==b==c,("NVAPI",fn,row,[t[:2] for t in (a,b,c)]))
    inputs=list(product((0,1),(0x1b06,0x1cb6,0x1c82,0x1d01,0x1c81),(0,-4,-104),
                  ("","allocate","info","pci","mismatch","status","mask","invalid","no-output","no-gpu","version","type","count","reading")))
    for legacy in (0,1):
        for index,mask in product([0,1,31,32,255],[0,1,2,0x80000000,0xffffffff]):
            inputs.append((legacy,0x1c82,0 if legacy else -104,"",index,mask))
    for row in inputs:equal("query",row)
    arch=list(product(range(4),(0,1),(0x120,0x130,0x140),(0,2,6,7,8,9,0xffffffff),(0,1)))
    for row in arch:equal("gate",row)
    topo=list(product((0x47,0),(0x31,0),(6,7,8),(0,1,2),(0,1,4)))
    for row in topo:equal("topo",row)
    c=cpus[1]
    for native in (1,0xffffffff):
        sp=c.frame(rax=native,rbx=0,r12=0)
        c.step(0x115e7f,0x1165bf)
        check(c.i(sp+0x68)==native,"NVAPI failure status")
    return dict(verified_interfaces=7*len(cpus),voltage_reporting=len(inputs),architecture=len(arch),topology=len(topo))
