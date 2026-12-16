"""Exercise PMGR through the native transport, comparing complete table buffers."""
from board391_cases import Board,compare,check,U
from struct import pack
from itertools import product

SPEC={
    1:(48,0x610,0x1a40,0x610),
    2:(64,0x630,0x34e8,0xc40),
    4:(32,0x410,0x2050,0x410),
    5:(80,0xec0,0x2670,0xe60),
    6:(24,0,0x2500,48)
}
class PowerTables(Board):
    def __init__(self,pe,moved,meta):
        super().__init__(pe,moved,meta)
        a=self.wide
        self.pwr=self.mem+0x110000
        self.src=self.pwr+(0x898 if a else 0x464)
        self.dev=self.pwr+(0xd00 if a else 0x6c8)
        self.chan=self.pwr+(0xf20 if a else 0x7e8)
        self.rel=self.pwr+(0x1138 if a else 0x904)
        self.pol=self.pwr+(0x1a28 if a else 0x10f8)
        self.flags=self.pwr+(0xce0 if a else 0x6a8)
        self.ct=24 if a else 16
        self.fn=self.stub(self.encode,3)
        self.sample=self.stub(self.measure,3)
        self.put(self.clk+(0x658 if a else 0x330),self.stub(self.readclock,7))
        self.put(self.v+(0x228 if a else 0x118),self.stub(self.rail,3))
        self.domain=self.mem+0x120000
        self.cg=self.clk+(0x27c0 if a else 0x1ee0)
        self.activate=self.stub(lambda *args:0,4)
        if not a:self.put(self.base+0x88b888,self.stub(lambda:2,0))
    def start(self,g,z,t,b):
        if self.k!=6 or self.wide:return super().start(g,z,t,b)
        # The inherited x86 subtype-6 wrapper reserves 16 timer bytes
        # adjacent to the handle and input pointer. Only model its own frame.
        check(g==self.g and not z and not b and not any(self.r(t,16)),"PMGR6 timer")
        self.time=t
        self.events.append("timer")
        self.w(t,b"\x53"*16)
    def readclock(self,g,c,i,out,x,y,z):
        check((g,c,i&U,x,y,z)==(self.g,self.clk,23,0,0,0),"clock input")
        self.events.append("clock")
        self.d(out,0 if self.fault==26 else 735000)
        return 0x36 if self.fault==25 else 0
    def rail(self,g,v,i):
        check((g,v,i&255)==(self.g,self.v,1),"rail input")
        self.events.append("rail")
        return 255 if self.fault==27 else 1
    def measure(self,g,p,o):
        check(g==self.g and p==self.pwr,"source owner")
        self.events.append(("measure",self.r(o,2)))
        return 0xf111
    def encode(self,g,o,out):
        check(g==self.g,"PMGR record")
        self.events.append(("serialize",self.r(o,2)))
        if self.fault==28:return 0x60
        self.w(out,self.r(o,2)+bytes(range(2,30)))
        return 0
    def serialize(self,g,h,out):
        check((g,h,out)==(self.g,self.dev,self.dst) and self.i(self.busy)==1,"board serializer")
        check(self.i(out+8)==0x8411,"PMGR prefix")
        self.events.append("device")
        self.w(out+12,bytes(range(100)))
        return 0x33 if self.fault==28 else 0
    def alloc(self,k,n,tag):
        check((k&U,n,tag&U)==(0,24,0x38315750) and not self.live,"PMGR6 allocation")
        self.events.append("pool")
        if self.fail:return 0
        self.w(self.heap,b"\x88"*40)
        self.live=True
        self.length=24
        return self.heap
    def synchronous(self,g,p,c,r,d,q,cb,arg,seq,t):
        k=self.k
        f=self.fault
        check((g,p,q&U,cb,arg,t)==(self.g,self.pmu,1,0,0,self.time),"power sync")
        if k!=6:check(self.i(self.busy)==1,"power lease")
        if k in (2,6):
            desc=self.region(self.dst if k==2 else self.heap,4,64 if k==2 else 24,0xc40 if k==2 else 0)
            check(self.r(d,2*self.half)==desc+bytes(self.half),"legacy channel descriptor")
            self.events.append(("legacy",self.r(c,28),self.r(self.ptr(d),24)))
            self.w(r,bytes((11 if f==2 else 24,7 if f==3 else 8,0,0,int(f==4),int(f!=5),int(f==6),
                11 if f==7 else 1 if k==2 else 3)))
        else:
            x=self.descriptor(c,r,d)
            self.respond(x,r)
            if f==8:self.byte(x+12,17)
            if f==9:self.byte(x+15,17)
        return self.error
    def graph(self,h,base,types):
        a=self.wide
        mask=(1<<len(types))-1
        self.d(h,mask)
        self.byte(h+4,1)
        self.byte(h+self.ct,32)
        self.byte(h+self.ct+1,len(types)-1)
        self.put(h+8,base)
        for j,typ in enumerate(types):
            o=base+0x100+j*0x300
            self.put(base+self.size*j,o)
            self.w(o,bytes(0x300))
            self.w(o,bytes((typ,j)))
            self.put(o+self.ct,self.fn)
        return base+0x100
    def trial(self,die,k,f,fw=0):
        self.k=k
        a=self.wide
        width,size,off,n=SPEC[k]
        h={1:self.src,2:self.chan,4:self.dev,5:self.pol,6:self.dev}[k]
        self.begin(die,24,k,h,0x1000,off,n,False,f,fw,0x35 if f==10 else 0)
        self.w(self.pwr,bytes(0x2400))
        self.put(self.g+(0x1f98 if a else 0x16c8),self.pwr+int(f==11))
        self.byte(self.pwr+(0xcc8 if a else 0x69c),int(f!=12))
        self.d(self.pwr+(0xcf8 if a else 0x6c0),0x8411)
        self.byte(self.pwr+(0x2078 if a else 0x1454),0x25)
        self.w(self.buf,pack("<I",1)+bytes(range(4,24)))
        base=self.mem+0x130000
        dev=self.graph(self.dev,base,[2,4])
        src=self.graph(self.src,base+0x2000,[2,4,6,7,8,9,0x30])
        ch=self.graph(self.chan,base+0x4000,[8,5,6,9])
        rel=self.graph(self.rel,base+0x6000,[0,0])
        pol=self.graph(self.pol,base+0x8000,[10])
        dom=self.graph(self.cg,base+0xa000,[4,4])
        self.d(self.clk+(0x29f8 if a else 0x201c),3)
        for j in range(2):
            self.d(dom+j*0x300+(0x40 if a else 0x24),0x10000 if not j else 0x20000)
        for j in range(7):
            o=src+j*0x300
            self.put(o+(0x80 if a else 0x48),self.sample)
            self.w(o+(0x90 if a else 0x50),bytes(range(40)))
        self.byte(ch+(0x70 if a else 0x48),2)
        self.byte(rel+(0x40 if a else 0x24),1)
        self.d(self.pwr+(0x1354 if a else 0xa24),0x1253)
        self.w(self.pwr+(0x1358 if a else 0xa28),bytes(range(32)))
        self.w(self.pwr+(0x1778 if a else 0xe48),bytes(range(16)))
        self.w(self.pwr+(0x19f8 if a else 0x10c8),b"\xff\xff")
        self.put(pol+(0x1d8 if a else 0x1b8),self.activate)
        if f==13:self.put(h+8,0)
        if f==14:self.byte(h+self.ct,33)
        if f==15:self.byte(h+self.ct,0)
        if f==16:self.put(self.ptr(h+8),0)
        if f==17:self.put(self.ptr(self.ptr(h+8))+self.ct,0)
        if f==18:self.byte(self.ptr(self.ptr(h+8)),0x79)
        if f==19:self.byte(src+2*0x300,0x4b)
        if f==20:self.byte(rel+(0x40 if a else 0x24),13)
        if f==29:self.byte(ch+1,3)
        if f==30:self.d(self.buf,2)
        if f==31 and k!=6:width+=1
        if f==32 and k!=6:size+=1
        old=self.r(self.buf,0x1000)
        if a:rc=self.call(0x388d50,self.g,self.pwr,k,width,size,self.buf)
        else:
            self.reg(ebx=k,edx=width,ecx=self.buf)
            rc=self.call(0x71fe90,self.g,self.pwr,size)
        check(self.i(self.busy)==int(f==22) and not self.live,"power cleanup")
        check(self.r(self.buf,0x1000)==old,"power host input")
        check(self.r(self.dst-8,8)==self.r(self.dst+n,8)==b"\xa3"*8,"power bounds")
        return rc&U,list(self.events),self.r(self.flags,16),self.r(self.dst,n)
def verify(x,p,moved,meta):
    pair=[PowerTables(pe,moved,meta) for pe in (x,p)]
    n=0
    for die,k,f in product((7,8),SPEC,range(33)):
        case=(die,k,f)
        a,b=(c.trial(*case) for c in pair)
        compare(case,a,b)
        if not f:check(not a[0] and a[2][2*k:2*k+2]==b"\1\1",("power not accepted",case,a[:2]))
        n+=1
    for k,fw in product((1,4,5),(1,3,0x7e,0xff)):
        case=(7,k,0,fw)
        compare(case,*(c.trial(*case) for c in pair))
        n+=1
    return n
