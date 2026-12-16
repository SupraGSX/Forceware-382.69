"""Control Panel connector and cached-scaling updates on two instruction sets."""
from itertools import product
from images import check
from dp_cases import Local
from link_cases import cdecl
from unicorn import x86_const as r
import unicorn as uc

class Mask(Local):
    def __init__(self,p,moved):
        super().__init__(p,moved)
        self.gpu=self.mem+0x2000
        self.out=self.mem+0xb000
        if self.wide:
            self.hook(0xc2b58,self.switch,6)
            self.hook(0xaa42c,self.panel,2)
        else:
            def callback(u,at,n,unused):
                sp=self.rr(self.sp)
                if at==self.base+0xa1c4a:
                    val=self.switch(*(self.ptr(sp+j*4) for j in range(1,7)))
                else:
                    val=self.panel(self.rr(r.UC_X86_REG_ECX),self.rr(r.UC_X86_REG_EBX))
                self.rw(self.ip,self.ptr(sp))
                self.rw(self.sp,sp+4)
                self.rw(self.ax,val)
            for addr in [0xa1c4a,0x8be25]:
                self.u.hook_add(uc.UC_HOOK_CODE,callback,begin=self.base+addr,end=self.base+addr)
    def panel(self,owner,mask):
        check(owner in (0,self.gpu),"panel owner")
        return int(bool(self.panels&mask))
    def switch(self,*args):
        check(tuple(v&0xffffffff for v in args)==(6,1,0,255,255,1),"setting identity")
        return self.combine
    def index(self,kind,mask):
        self.w(self.out-4,b"\x81"*12)
        if self.wide:
            a=self.call(0x875e8,kind,mask,self.out)
            b=self.call(0x876c8,kind,mask)
        else:
            self.rw(r.UC_X86_REG_EAX,kind)
            self.rw(r.UC_X86_REG_EDX,mask)
            self.rw(r.UC_X86_REG_EDI,self.out)
            a=cdecl(self,0x71234)
            self.rw(r.UC_X86_REG_EAX,kind)
            b=cdecl(self,0x71304,mask)
        check(self.r(self.out-4,4)+self.r(self.out+4,4)==b"\x81"*8,"index extent")
        return a,self.i(self.out),b
    def reverse(self,kind):
        if self.wide:return self.call(0x185398,self.gpu,kind)
        self.rw(r.UC_X86_REG_EAX,kind)
        return cdecl(self,0x13d3fc,self.gpu)
    def run_cases(self):
        rows=[]
        masks=[0,0x1101,0xff00,0xffffffff,0x80000100,0x01000100]+[1<<b for b in range(32)]
        for k,x in product((0,1,2,3,4,255,0xffffffff),masks):
            rows.append(self.index(k,x))
        for self.panels,live in product((0,0xf0ff0000,0x55555500,0xffffffff),(0,0x55555555,0xffffffff)):
            self.d(self.gpu+(0x248 if self.wide else 0x244),live)
            self.d(self.gpu+(0x264 if self.wide else 0x260),0x70008200)
            for x in masks:
                rows.append(cdecl(self,0x1854a8 if self.wide else 0x13d4d3,self.gpu,x,live))
            for self.combine,t,n in product((0,1),(0,0x10,0x20,0x40,0x80,0xc0),range(16)):
                rows.append(self.reverse(t+n))
        return rows

def compare(ref,native,meta,moved):
    a=Mask(ref,moved).run_cases()
    b=Mask(native,moved).run_cases()
    check(len(a)==len(b),"mask cases")
    for j,(x,y) in enumerate(zip(a,b)):check(x==y,("mask mapping",j,x,y))
    return dict(connectors=len(a),rebase=moved)
