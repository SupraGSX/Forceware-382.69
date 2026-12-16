"""Fan devices, cooler policy, load and status through the entry hooks."""
from board391_cases import Board,compare,check,U
from perf391_cases import Tables
from itertools import product
from struct import pack

SITES=((0x776150,0x3eedf0),(0x776210,0x3eef10),(0x775ed0,0x3eeab0),(0x775b70,0x3ee690))
class Fan(Board):
    def __init__(self,pe,moved,meta):
        super().__init__(pe,moved,meta)
        a=self.wide
        self.fan=self.mem+0x110000
        self.state=self.fan+(0x12fa if a else 0xfb6)
        self.dev=self.fan+(0x1300 if a else 0xfbc)
        self.control=self.fan+(0x1738 if a else 0x11f8)
        self.ctx=self.mem+0x114000
        self.t0=self.ctx+(16 if a else 8)
        self.serializer=self.stub(self.encode,3)
    def encode(self,g,h,d):
        check((g,h,d)==(self.g,self.group,self.dst) and self.i(self.busy)==1,"fan serializer")
        check(self.r(d,self.n)==bytes(self.n),"clean fan surface")
        self.events.append("encode")
        step=96 if self.k==1 else 64
        self.w(d,pack("<II",0x200001,self.i(h)))
        for i in self.ids:
            row=d+16+step*i
            self.w(row,bytes((i+j+1)&255 for j in range(step)))
            self.byte(row,self.r(self.ptr(self.array+i*self.size),1)[0])
            self.byte(row+1,i+7)
        return 0x37 if self.fault==20 else 0
    def synchronous(self,g,p,c,r,d,q,cb,ctx,seq,t):
        if self.k==3:
            check(t==self.timer,"native query timer")
            m=self.i(self.buf+4)
            check(self.r(self.dst,8)==pack("<II",0x200001,m) and self.r(self.dst+8,0x408)==bytes(0x408),"query mask")
            self.time=t
            for i in self.ids:
                row=self.dst+16+i*32
                self.w(row,bytes(range(1,33)))
                self.byte(row,self.r(self.ptr(self.array+i*self.size),1)[0])
            if self.fault==25:self.byte(row,42)
            if self.fault==26:self.byte(self.dst+2,1)
            if self.fault==27:self.d(self.dst+4,0)
        if self.k==2:
            check(self.i(self.busy)==int(self.fault==22),"load should have no lease")
            self.d(self.busy,1)
        rc=Tables.synchronous(self,g,p,c,r,d,q,cb,ctx,seq,t)
        if self.k==2:self.d(self.busy,int(self.fault==22))
        return rc
    def trial(self,die,k,bank,f,fw=0):
        self.k=k
        a=self.wide
        active=(self.control if k==1 else self.dev)
        h=active+(0x218 if a else 0x11c)*bank
        size=(0xa10,0xc10,64,0x410)[k]
        self.begin(die,18,k,h,528,(16,0xa20,0x1630,0x1630)[k],size,k==3,f,fw,0x35 if f in (12,13) else 0)
        self.put(self.g+(0x1e78 if a else 0x1638),self.fan+int(f==28))
        self.w(self.state,b"\x44\x44\1\1\1\1")
        if f==15:self.byte(self.state+3,0)
        if f==16:self.byte(self.state+4,0)
        self.w(self.ctx,bytes(80))
        self.put(self.ctx+self.size,self.timer if f!=17 else 0)
        self.ids=(0,3,15) if k==3 else (0,1,3,31)
        for i in self.ids:
            self.configure(i,1 if k==1 else 1+i%2)
            o=self.ptr(self.array+self.size*i)
            self.put(o+(24 if a else 16),self.serializer)
            self.byte(o+(0x81 if a else 0x4d),81+i)
            if k==1:
                for j in range(3):self.d(o+(0x74 if a else 0x50)+12*j,1000+500*j)
        self.d(h,self.i(self.buf+4))
        self.w(self.buf+16,b"\x6a"*512)
        self.put(h+(0x98 if a else 0x58),self.serializer)
        for p in (active,h):
            self.byte(p+4,4)
            self.byte(p+(25 if a else 17),31)
        if f==16:self.byte(active+4,0)
        if f==17:self.byte(active+(25 if a else 17),255)
        if f==18:self.put(self.array+3*self.size,0)
        if f==19:self.byte(o,7)
        if f==29:self.byte(h+(24 if a else 16),16)
        if f==30:self.put(o+(24 if a else 16),0)
        if k==1 and f==31:self.d(o+(0x80 if a else 0x5c),1000)
        if k==1 and f==32:self.d(o+(0x8c if a else 0x68),1500)
        if f==33:self.d(self.buf+4,0xffff0000)
        if f==34:self.put(h+(0x98 if a else 0x58),0)
        if hasattr(self,"bind_real"):self.bind_real(h,k)
        args=(self.g,self.fan)
        if k==2 and not a:
            self.reg(esi=self.g)
            args=(self.fan,)
        if k in (0,1):args+=(bank,)
        if k==3:args+=(self.buf,self.ctx)
        rc=self.call(SITES[k][a],*args)
        if self.later:
            check(self.live and self.i(self.busy)==int(k!=2),"late fan completion")
            cb,args=self.later
            self.call(cb-self.base,*args)
        check(not self.live and self.i(self.busy)==int(f==22),"fan release")
        check(self.r(self.dst-8,8)==self.r(self.dst+self.n,8)==b"\xa3"*8,"fan bounds")
        state=self.r(self.state,6)+self.r(self.ctx,1)+self.r(self.t0,8)+self.r(self.buf,528)
        return rc&U,list(self.events),state,self.r(self.dst,size)
def verify(x,p,moved,meta):
    pair=[Fan(pe,moved,meta) for pe in (x,p)]
    n=0
    for die,(k,bank),f in product((7,8),((0,0),(0,1),(1,0),(1,1),(2,0),(3,0)),range(35)):
        case=(die,k,bank,f)
        a,b=(c.trial(*case) for c in pair)
        compare(case,a,b)
        if not f:
            check(not a[0],("fan valid",case,a[:2]))
            if k==0:check(a[3][16:24]==bytes((1,0,7,3,81,0,0,0)),"PWM and pin")
            if k==1:check(a[3][16:24]==bytes((1,0,7,255,3,4,5,0)),"Nov 9 cooler")
            if k==2:check(a[2][:2]==b"\1\1","loaded state")
            if k==3:check(a[2][6:9]==b"\1\x12\x08","native query ack")
        n+=1
    for k,fw in product(range(4),(0,1,2,3,5,7,13,35,0x7f,0xff)):
        case=(7,k,0,0,fw)
        compare(case,*(c.trial(*case) for c in pair))
        n+=1
    return n
# Selected non-pointer values from the original 1050 Ti profile. Rebuild
# each bank with the native pointer table and call the unmodified XP group,
# slot iterator, row locator and fan object serializers on each architecture.
class Actual(Fan):
    def bind_real(self,h,k):
        a=self.wide
        o,mask=self.obj,self.obj+0x400
        self.w(h,bytes(0x218 if a else 0x11c))
        self.w(h,bytes((1,0,0,0,1,1,0,0)))
        self.put(h+8,self.array)
        self.put(h+(16 if a else 12),mask)
        self.w(mask,pack("<BB6xI",32,1,1))
        self.byte(h+(24 if a else 16),32)
        self.w(self.array,bytes(32*self.size))
        self.put(self.array,o)
        self.w(o,bytes(0x100))
        self.byte(o,1 if k else 2)
        self.put(h+(0x98 if a else 0x58),self.base+(0x17f800 if a else 0x568200))
        self.put(h+(0x90 if a else 0x54),self.base+(0x4d2430 if a else 0x831250))
        self.put(h+(0x70 if a else 0x44),self.base+(0x17fae0 if a else 0x568460))
        self.put(h+(0xf8 if a else 0x88),self.base+((0x3ef470 if k else 0x3eff60) if a else (0x776660 if k else 0x776f20)))
        self.put(o+(24 if a else 16),self.base+((0x4d4af0 if k else 0x4d5dd0) if a else (0x833140 if k else 0x833ed0)))
        if k:
            self.w(o+(0x40 if a else 0x24),pack("<BBH",self.cooler,0,200))
            self.w(o+(0x58 if a else 0x34),pack("<23I",0,66,0xffbe,0x2b23,0x10a,1024,4096,
                0x3bf8,0,0,0x3c00,8520,700,0x5f00,65536,3370,0,0,0,0,0,0,0xff0000))
        else:
            self.w(o+(0x74 if a else 0x40),pack("<16I",2,0,3370,0x20d01,0,0,65536,4096,10,27000,65536,
                0x01061388,1000,0,0,96))
            self.w(o+(0xb8 if a else 0x80),pack("<4I",2949,0,0,0))
def serializers(x,p,moved,meta):
    pair=[Actual(pe,moved,meta) for pe in (x,p)]
    n=0
    for k,bank in product((0,1),(0,1)):
        for cooler in ((0,1,7,15) if k else (0,)):
            for c in pair:c.cooler=cooler
            case=(7,k,bank,0)
            a,b=(c.trial(*case) for c in pair)
            compare(case,a,b)
            check(a[0]==0 and a[3][16]==2-k,("real fan serializer",case,a[0]))
            if k:check(a[3][17:20]==bytes((0,cooler,255)),"cooler in policy")
            else:check(a[3][20]==13,"fan pin")
            n+=1
    return n
