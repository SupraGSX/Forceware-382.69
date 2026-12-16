"""Compare PERF short commands and actual lease logic to November 9."""
from struct import pack
from itertools import product
from calls391 import Calls,U,check

class Perf(Calls):
    def __init__(self,pe,moved,meta):
        super().__init__(pe,moved,meta)
        a=self.wide
        self.perf=self.mem+0x20000
        self.u.mem_map(self.perf,0x30000)
        self.info=self.mem+0x10000
        self.child=self.mem+0x12000
        self.put(self.g+(0x1e88 if a else 0x1640),self.info)
        self.put(self.g+(0x1e80 if a else 0x163c),self.perf)
        self.put(self.info+(0x3d8 if a else 0x1f0),self.stub(self.domain,3))
        self.stop_at([0x74a769,0x74a783]) if not a else None
    def domain(self,g,info,index):
        check((g,info)==(self.g,self.info),"INFO owner")
        self.events.append(("domain",index&U))
        return (255,2,1,0,5)[index&U]
    def respond(self,x,reply):
        super().respond(x,reply)
        self.d(x+12,0xdead5555)
    def trial(self,die,op,enable,child,flags,fault=0,fw=0,error=0):
        a=self.wide
        self.init(die,fault,fw,error)
        self.w(self.cmd,bytes([26,28,0,0,2]))
        self.d(self.perf+(0x2325c if a else 0x218bc),3)
        self.byte(self.perf+(0xae2 if a else 0x58e),1)
        src=self.data
        self.w(src,pack("<8BI",op,21,0,0,enable,17,3,0,flags))
        self.byte(src+49,0)
        self.put(self.pmu+(0xd90 if a else 0x80c),self.child if child else 0)
        self.w(src+204,bytes(12))
        if child:
            self.d(self.child+8,0x380 if child!=3 else 0x1000000)
            self.w(self.child+0x28,pack("<QB",0x8900733512128044,2))
            self.w(src+204,pack("<QI",0x8900733512128044,0x2000380+int(child==2)))
        if fault==10:self.byte(src+6,4)
        if fault==11:self.byte(src+2,1)
        if fault==12:self.byte(src+49,8)
        if fault==13:self.byte(src+204,1)
        if fault==14:self.byte(self.cmd+4,0)
        self.w(self.desc,self.region(src,4,216)+self.region(src+int(fault==15),4,216+int(fault==16)))
        params=(self.g,self.pmu,self.cmd,self.reply,self.desc,1,0,0,self.hdl,self.timer)
        if a:
            rc=self.invoke((0x3ba611,0,0,0,""),params,True)
        else:
            sp=self.frame(ecx=self.sync,esi=self.g,edi=self.pmu)
            self.w(sp,pack("<10I",*params))
            end=self.run(0x74a763)
            rc=self.readreg("eax")
            check(end==self.base+(0x74a769 if rc else 0x74a783) and self.rr(self.sp)==sp+40,"x86 perf branch")
        return rc,list(self.events),self.r(src,216)

def small(x,p,moved,meta):
    pair=[Perf(pe,moved,meta) for pe in (x,p)]
    n=0
    def compare(*case):
        nonlocal n
        a,b=[c.trial(*case) for c in pair]
        check(a==b,("PERF",case,a[:2],b[:2]))
        n+=1
    for die,op,fault in product((6,7,8),(0,1,2,3,4,5,6,7,8,9,10,11),range(17)):
        compare(die,op,1,1,0x1013245,fault)
    for die,en,obj,f in product((7,8),(0,1,2),range(4),(0,0x107ffff,0x1011111,0x2000000,U)):
        compare(die,6,en,obj,f)
    for op,fw in product((1,5,6),range(256)):
        compare(7,op,1,1,0x700eb,0,fw)
    for die,op in product((7,8),(0,1,2,5,6,10)):
        compare(die,op,1,1,0x10000,0,0,35)
    return n
from calls391 import Inline
class Tables(Inline):
    def __init__(self,pe,moved,meta):
        super().__init__(pe,moved,meta)
        a=self.wide
        self.perf=self.mem+0x20000
        self.cpu=self.mem+0x30000
        self.u.mem_map(self.perf,0x70000)
        self.slot=self.base+(int(meta["surface"]["slots"],16) if a else 0xefb550)
        self.busy=self.slot+self.size
        self.put(self.g+(0x1e80 if a else 0x163c),self.perf)
        self.h(0x1801e0 if a else 0x568a00,self.serialize,3)
        self.put(self.g+(0x2b8 if a else 0x15c),self.stub(self.start,4))
    def serialize(self,g,group,dst):
        check((g,group,dst)==(self.g,self.group,self.dst),"table serialization arguments")
        check(self.i(self.busy)==1 and self.r(dst,self.n)==bytes(self.n),"locked table clearing")
        check(self.r(dst-1,1)==self.r(dst+self.n,1)==b"\xa3","adjacent tables")
        self.w(dst,b"\xbe"*self.n)
        self.events.append("serialize")
        return 0x78 if self.fault==12 else 0
    def start(self,g,z,t,b):
        check(g==self.g and not z and not b and not any(self.r(t,24)),"timer")
        self.time=t
        self.events.append("timer")
        self.w(t,b"\x53"*24)
    def synchronous(self,g,p,c,r,d,q,cb,context,seq,t):
        check((g,p,q&U,context,t)==(self.g,self.pmu,1,self.heap,self.time),"table request")
        check(self.i(self.busy)==1 and self.live and self.i(seq)==0,"live table")
        x=self.descriptor(c,r,d)
        if self.error and self.fault!=13:return self.error
        self.respond(x,r)
        if self.fault==10:self.byte(x+12,4)
        if self.fault==11:self.byte(x+13,1)
        args=(g,0 if self.fault==8 else r,context,0x15745,0x46 if self.fault==9 else 0)
        if self.fault==14:self.later=(cb,args)
        else:self.interrupt_call(cb,*args)
        return self.error
    def trial(self,die,kind,fault,fw,error):
        self.init(die,fault,fw,error)
        self.n=(0x210,0x410,0xa10)[kind]
        self.dst=self.cpu+(0x5f48,0x5b38,0x6368)[kind]
        self.w(self.dst-4,b"\xa3"*(self.n+8))
        self.later=None
        a=self.wide
        self.byte(self.perf+(0x80c8 if a else 0x6c14),int(fault!=15))
        self.byte(self.pmu+(0x955 if a else 0x541),int(fault!=16))
        self.d(self.perf+(0x7c30 if a else 0x6988),int(fault!=17))
        self.group=self.perf+((0x77f8,0x7a18,0x7c40) if a else (0x6748,0x686c,0x6998))[kind]
        self.d(self.group,int(fault!=18))
        self.byte(self.group+4,int(fault!=19))
        self.byte(self.group+(25 if a else 17),255 if fault==20 else 1)
        self.put(self.slot,0 if fault==21 else self.pmu)
        self.d(self.busy,int(fault==22))
        self.put(self.slot+(16 if a else 8),self.g+int(fault==23))
        self.put(self.slot+(24 if a else 12),self.pmu)
        self.put(self.slot+(40 if a else 20),self.cpu)
        self.d(self.slot+(12 if a else 24),int(fault!=24))
        if a:
            rc=self.call((0x3bb660,0x3bb770,0x3bb200)[kind],self.g,self.perf)
        elif kind==2:
            rc=self.call(0x74b230,self.g,self.perf)
        else:
            self.reg(eax=self.perf,edi=self.g)
            rc=self.call((0x74b500,0x74b590)[kind])
        if self.later:
            check(self.live and self.i(self.busy)==1,"delayed lease")
            cb,args=self.later
            self.call(cb-self.base,*args)
        check(not self.live and self.i(self.busy)==int(fault==22),"table cleanup")
        return rc&U,list(self.events),self.r(self.dst-4,self.n+8)

def verify(x,p,moved,meta):
    pair=[Tables(pe,moved,meta) for pe in (x,p)]
    n=0
    for die,k,fault in product((7,8),range(3),range(25)):
        case=(die,k,fault,0,0x43 if fault==13 else 0)
        a,b=[c.trial(*case) for c in pair]
        check(a==b,("table",case,a[:2],b[:2]))
        n+=1
    for die,k,fw,err in product((7,8),range(3),(0,1,2,0x10,0x1f,0x43,0xff),(0,0x45)):
        case=(die,k,0,fw,err)
        a,b=[c.trial(*case) for c in pair]
        check(a==b,("table firmware",case,a[:2],b[:2]))
        n+=1
    return dict(table=n,small=small(x,p,moved,meta))
