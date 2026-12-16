"""Run the original descriptor constructor/destructor around the new layout."""
from calls391 import Calls,check,U
from itertools import product
from struct import pack

class Rom(Calls):
    def __init__(self,pe,moved,meta):
        super().__init__(pe,moved,meta)
        a=self.wide
        self.power=self.mem+0xe000
        self.board=self.mem+0xf000
        self.image=self.mem+0x10000
        self.service=self.mem+0x11000
        self.outer=self.mem+0x12000
        self.old=self.mem+0x13000
        self.ext=self.mem+0x14000
        self.prefix=56 if a else 32
        self.ready=self.board+(0x4e if a else 0x32)
        self.h(0x471b0 if a else 0x460dd0,self.reserve,2)
        self.h(0x5ddb0 if a else 0x474aa0,self.release,1)
        self.put(self.g+(0x1f98 if a else 0x16c8),self.power)
        self.put(self.g+(0x1f90 if a else 0x16c4),self.image)
        self.put(self.g+(0x1ec8 if a else 0x1660),self.service)
        self.put(self.image+(0x420 if a else 0x218),self.outer)
        self.put(self.outer,self.ext)
        self.put(self.board+(0x58 if a else 0x38),self.stub(self.read,6))
        self.put(self.power+(0x5f8 if a else 0x300),self.stub(self.adjust,3))
        self.put(self.g+(0x2b8 if a else 0x15c),self.stub(self.start,4))
        self.put(self.g+(0x3b8 if a else 0x1dc),self.stub(self.cpuctl,4))
        self.byte(self.board+1,7)
    def reserve(self,out,n):
        n&=U
        check(n in (self.prefix,72 if self.wide else 44),"descriptor alloc")
        ext=n!=self.prefix
        self.events.append(("alloc",ext))
        if self.fault==(2 if ext else 1):return 0x51
        p=self.ext if ext else self.old
        self.live_set[p]=n
        self.w(p,b"\xcd"*(n+8))
        self.put(out,p)
        return 0
    def release(self,d):
        n=self.live_set.pop(d)
        check(self.r(d+n,8)==b"\xcd"*8,"ROM bounds")
        self.events.append(("free",d==self.ext))
    def read(self,g,p,b,off,out,n):
        check((g,p,b,off&U,n&0xffff)==(self.g,self.power,self.board,self.start_at-6,4),"ROM size read")
        self.events.append("read")
        self.d(out,{4:16,5:U}.get(self.fault,0x1010))
        return 0x34 if self.fault==3 else 0
    def factory(self,die,t,f):
        self.init(die,f)
        self.live_set={}
        self.byte(self.ready,int(f==6))
        self.start_at=15 if f==7 else 0x8000
        args=(self.g,self.image,t,self.board,self.start_at)
        if self.wide:
            sp=self.frame(rcx=self.g,rdx=self.image,r8=t,r9=self.board)
            self.d(sp+32,self.start_at)
            self.advance(0x4accb4,0x4accb9)
            d=self.readreg("rax")
        else:d=self.call(0xefbc75,*args)
        result=0
        if d:
            result=2 if d==self.ext else 1
            if result==2:
                check(self.r(d,self.prefix)==self.r(self.old,self.prefix),"ROM prefix")
                check(self.r(d+self.prefix,12)==pack("<3I",0x8000,0x1000,0x38524f4d),"extent")
            target=self.ptr(d+(48 if self.wide else 28))
            self.call(target-self.base,self.g,self.power,d)
        check(not self.live_set,"descriptor leak")
        return result,list(self.events)
    def adjust(self,g,p,b):
        check((g,p,self.i(b))==(self.g,self.power,0x8000),"range input")
        self.events.append("base")
        self.d(b,{11:0x9008,12:0xfffff000}.get(self.fault,0x9000))
        return 0x43 if self.fault==10 else 0
    def cpuctl(self,g,a,b,r):
        check((g,a&U,b&U,r&U)==(self.g,0,0,0x10a100),"CPUCTL read")
        self.events.append("cpuctl")
        return {13:0x50,14:U}.get(self.fault,0x60)
    def start(self,g,a,b,v):
        check((g,a&U,v&U)==(self.g,0,0) and not any(self.r(b,24)),"timer")
        self.tm=b
        self.w(b,b"\xf2"*24)
        self.events.append("timer")
    def synchronous(self,g,p,c,r,d,q,cb,context,seq,t):
        check((g,p,q&U,cb,context,t)==(self.g,self.pmu,1,0,0,self.tm),"ROM sync")
        f=self.fault
        if self.op:
            check(self.r(d,2*self.half)==self.region(0,0,0)+self.region(self.data,8,256,self.n),"ROM read descriptor")
            check(self.r(c,12)==pack("<6BHI",12,32,0,0,1,7,self.n,self.offset),"ROM read")
            self.events.append(("read",self.r(c,32)))
            self.w(r,bytes((1 if f==2 else 12,6 if f==3 else 49 if f==4 else 7,0,0,0,int(f!=5),int(f==6))))
            if not self.error:self.w(self.data,b"\xa1"*self.n)
        else:
            x=self.descriptor(c,r,d)
            check(self.r(x+12,12)==pack("<III",7,0x9000,0xa000),"ROM base limit")
            self.respond(x,r)
        return self.error
    def trial(self,die,op,f,addr,n,fw=0):
        self.init(die,f,fw,0x23 if f==1 else 0)
        self.n=n
        self.op=op
        self.offset=addr
        self.byte(self.ready,int(f!=15))
        self.put(self.ext,self.board+int(f==16))
        self.byte(self.ext+self.size,1 if f==17 else 2)
        self.w(self.ext+self.prefix,pack("<III",0x8000,0x1000,0x38524f4d+int(f==18)))
        svc=self.service+int(f==19)
        self.w(self.data-8,b"\x98"*272)
        if self.wide:rc=self.call(0x3a3c40,self.g,svc,self.board,op,addr,self.data,n)
        else:
            self.reg(ebx=self.g,ecx=op,edx=n)
            rc=self.call(0x737080,svc,self.board,addr,self.data)
        check(self.r(self.data-8,8)==self.r(self.data+256,8)==b"\x98"*8,"read bounds")
        return rc&U,list(self.events),self.r(self.data,256)

def verify(x,p,moved,meta):
    pair=[Rom(pe,moved,meta) for pe in (x,p)]
    count=0
    def compare(fn,*args):
        nonlocal count
        a,b=(getattr(c,fn)(*args) for c in pair)
        check(a==b,("ROM",fn,args,a,b))
        count+=1
        return b
    for case in product((0,6,7,8),(1,2),range(8)):compare("factory",*case)
    for die,op,f in product((7,8),range(4),range(20)):
        result=compare("trial",die,op,f,0x234,256)
        if op==1 and f in (13,14):check(result[0]==0x65 and result[1]==["cpuctl"],"halt should not submit")
        if op>=2:check(result[0]==31 and not result[1],"unexpected write")
    for addr,n in product((0,0xf00,0xfff,0x1000,0x1001,U),(0,1,2,255,256,257,65535)):
        compare("trial",7,1,0,addr,n)
    for fw in range(256):compare("trial",8,0,0,0,4,fw)
    return count
