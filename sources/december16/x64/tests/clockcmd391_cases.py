"""Native clock responses are validated before mutating XP's caller buffer."""
from voltage391_cases import Voltage,check,U
from struct import pack
from itertools import product

IDS=(4,6,16,18,19,20,23,24,25)
class Commands(Voltage):
    def __init__(self,pe,moved,meta):
        super().__init__(pe,moved,meta)
        self.clk=self.mem+0x10000
        self.put(self.g+(0x1e70 if self.wide else 0x1634),self.clk)
        self.fuse_obj=self.mem+0x16500
        self.fuse_ctx=self.mem+0x15a00
        self.stop_at([0x3f2d9f,0x3f2dcd] if self.wide else [0x7798a2,0x7798cd])
    def fuse(self,die,tag,flag,rev):
        self.setlate(die)
        a=self.wide
        self.put(self.clk+(0x4cb0 if a else 0x3354),self.fuse_ctx)
        self.byte(self.fuse_ctx+(0x431 if a else 0x239),rev)
        self.byte(self.clk+(0xd99 if a else 0x6e5),flag)
        self.byte(self.fuse_obj+(0x40 if a else 0x24),tag)
        if a:sp=self.frame(rax=0,r12=self.g,rdi=self.fuse_obj,rsi=self.clk)
        else:sp=self.frame(eax=0,ebp=self.g,edi=self.fuse_obj,esi=self.clk)
        ip=self.run(0x3f2d81 if a else 0x779885)
        check(self.rr(self.sp)==sp,"fuse stack")
        return ip==self.base+(0x3f2d9f if a else 0x7798a2)
    def synchronous(self,g,p,c,r,d,q,cb,ctx,seq,t):
        if c==self.cmd:return super().synchronous(g,p,c,r,d,q,cb,ctx,seq,t)
        check((g,p,r,q&U,cb,ctx,seq,t)==(self.g,self.pmu,self.reply,1,0,0,self.hdl,self.timer),"clock caller")
        x=self.descriptor(c,r,d)
        check(self.i(d+self.size+4)==0x118,"clock frame")
        f=self.fault
        if self.error:return self.error
        self.w(r,bytes((12 if f==2 else 13,3 if f==3 else 49 if f==4 else 8)))
        self.w(x+1,bytes((0 if f==5 else 1,0 if f==6 else 1,7 if f==7 else 0)))
        if self.op==1:
            for j in range(self.n):
                t=x+12+20*j
                self.d(t+4,821000+j)
                self.d(t+8,1024)
                self.d(t+16,256)
        if self.op==3:
            for j in range(32):self.d(x+8+4*j,1845000-j*500)
        if f==8:self.byte(x,255)
        if f==9:self.d(x+4,0xabad)
        if f==23:self.d(x+8,11)
        if f==24:self.d(x+252,7)
        if f==25:self.d(x+12,7)
        if f==26:self.d(x+24,7)
        return 0
    def trial(self,die,op,n,sub,f):
        a=self.wide
        self.op,self.n=op,n
        self.init(die,f,0,0x74 if f==1 else 0)
        src=self.data
        self.w(src,bytes(232))
        self.byte(src,op)
        self.d(self.volt+(0x5a0 if a else 0x2e0),U if f!=17 else 1)
        self.d(self.clk+(0x4cb8 if a else 0x3358),0x35)
        if op==1:
            self.byte(src+8,n)
            for j in range(min(n,12)):self.w(src+12+16*j,pack("<4I",1<<IDS[j%9],600000+j,(0,512,1024)[j%3],j*256))
            self.d(src+204,sub)
            for j in range(min(sub,2)):self.w(src+208+12*j,pack("<3I",j,806250,756250))
        elif op==2:
            self.w(src+4,pack("<III",sub,{2:24,3:2,4:4}.get(sub,0),0x35 if sub==3 else 0))
            if sub==3:self.w(src+16,bytes((n,0xa1)))
        elif op==3:self.d(src+4,n)
        if f==10:self.byte(src+3,1)
        if f==11:self.byte(src+8,31)
        if f==12:self.d(src+12,3)
        if f==13:self.d(src+20,1)
        if f==14:self.byte(src+18,1)
        if f==15:self.byte(src+17,2)
        if f==16:self.d(src+24,15)
        if f==18:self.byte(src+231,4)
        if f==19:self.d(src+28,16)
        if f==20:self.byte(src+209,1)
        if f==21:self.byte(src+220,0)
        self.w(self.cmd,bytes((28,28,0,0,int(f!=27))))
        self.byte(self.reply+1,48 if f!=28 else 11)
        self.w(self.desc,self.region(src,4,232)+self.region(src+int(f==29),4,232+int(f==30)))
        args=(self.g,self.pmu,self.cmd,self.reply,self.desc,1,0,0,self.hdl,self.timer)
        before=self.r(src,232)
        if a:rc=self.invoke((0x3f246a,0,0,0,""),args,True)
        else:
            sp=self.frame(eax=self.sync,ebp=self.pmu,ebx=0)
            self.w(sp,pack("<10I",*args))
            self.advance(0x7790fb,0x779105,40)
            rc=self.readreg("esi")
        if rc:check(before==self.r(src,232),"failed command changed caller")
        return rc,list(self.events),self.r(src,232)

def verify(x,p,moved,meta):
    pair=[Commands(pe,moved,meta) for pe in (x,p)]
    n=0
    for case in product((0,6,7,8),(2,10),(0,1),(0,1,2)):
        a,b=[c.fuse(*case) for c in pair]
        check(a==b==(case[0]>=7 or case[1:]!=(10,1,1)),("fuses",case))
        n+=1
    commands=[(1,i,j) for i in (0,1,3,9,12,13) for j in (0,1,2,3)]
    commands+=[(2,i,j) for i in (0,1,4) for j in (1,2,3,4)]
    commands+=[(3,i,0) for i in (0,1,16,sum(1<<j for j in IDS),U)]+[(0,0,0),(4,0,0)]
    success=set()
    for die,source,f in product((6,7,8),commands,range(31)):
        case=(die,*source,f)
        a,b=[c.trial(*case) for c in pair]
        check(a==b,("clock",case,a[0],b[0]))
        if not a[0] and die==7 and not f:success.add(source)
        n+=1
    check({(1,9,2),(2,4,3),(2,0,4),(3,16,0)}<=success,"valid commands")
    return n
