"""Synthetic XPDM contexts for AMD64/x86 comparisons of Falcon interfaces."""
from struct import pack
from unicorn import x86_const as rr
import unicorn as uc
from dp_cases import Local
from images import check
U=0xffffffff

class Machine(Local):
    def __init__(self,pe,moved,late):
        super().__init__(pe,moved)
        self.g=self.mem
        self.sec=self.mem+0x5000
        self.late=late
        self.handlers=0
        self.events=[]
    def put(self,where,x):self.w(where,pack(self.p.fm,x))
    def u(self,v):return v&U
    def byte(self,a,v):self.w(a,bytes((v&255,)))
    def h(self,where,method,n,cleanup=True):
        if self.wide:return self.hook(where,method,n)
        def invoke(u,at,size,arg):
            sp=self.rr(self.sp)
            value=method(*(self.i(sp+j*4+4) for j in range(n)))
            self.rw(self.sp,sp+4+(n*4 if cleanup else 0))
            self.rw(self.ax,value or 0)
            self.rw(self.ip,self.ptr(sp))
        self.u.hook_add(uc.UC_HOOK_CODE,invoke,begin=self.base+where,end=self.base+where)
    def stub(self,fn,n,cleanup=True):
        addr=self.mem+0x1b000+self.handlers*16
        self.handlers+=1
        self.w(addr,b"\xcc")
        self.h(addr-self.base,fn,n,cleanup)
        return addr
    def setlate(self,die):
        a=self.wide
        self.d(self.g+(0xcac if a else 0x710),die)
        self.d(self.g+(0xcb0 if a else 0x714),0x130)
        self.put(self.g+(0x1fc8 if a else 0x16e0),self.sec if die else 0)
        addr=self.late if a else 0xefd3a3
        self.put(self.sec+(0x370 if a else 0x1bc),self.base+addr if die in (7,8) else self.base+0x12345)
        self.events.clear()
    def readreg(self,name):return self.rr(getattr(rr,"UC_X86_REG_"+name.upper()))
    def reg(self,**kw):
        for k,v in kw.items():self.rw(getattr(rr,"UC_X86_REG_"+k.upper()),v)
    def advance(self,start,stop,delta=0):
        sp=self.rr(self.sp)
        end=self.run(start,stop)
        check(end==self.base+stop and self.rr(self.sp)==sp+delta,("control flow",hex(start),hex(stop),hex(end-self.base),self.rr(self.sp)-sp,delta))
    def copy(self,dst,src,n):
        check(n<0x20000,("copy length",hex(n)))
        self.w(dst,self.r(src,n))
        return dst
