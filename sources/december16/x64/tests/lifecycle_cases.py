"""Exercise the complete reset loop, WPR setting and native query branch."""
from itertools import product
from falcon import Machine,check,U
class Reset(Machine):
    def __init__(self,pe,moved,late):
        super().__init__(pe,moved,late)
        a=self.wide
        self.pmu=self.mem+0x7000
        self.ary=self.mem+0x9000
        self.sz=120 if a else 84
        self.put(self.pmu+(0xa58 if a else 0x614),self.ary)
        self.put(self.pmu+(0x390 if a else 0x1cc),self.stub(self.release,4))
        self.cb=self.stub(self.notice,5)
    def release(self,g,p,dst,extra):
        check((g,p)==(self.g,self.pmu),"sequence release")
        i,k=divmod(dst-self.ary,self.sz)
        check(k in (16,48 if self.wide else 40),"payload pointer")
        if extra:check(extra==dst+20+4*self.wide,"descriptor reference")
        self.events.append(("free",i,k==16,extra!=0))
    def notice(self,g,msg,ctx,h,rc):
        check((g,msg,rc&U)==(self.g,0,0xffff),"reset status")
        check(ctx==self.ary+(h&U)*self.sz,"reset context")
        self.events.append(("notice",h&U))
    def cancel(self,die,owner,has_cb):
        self.setlate(die)
        a=self.wide
        self.put(self.g+(0x1ef0 if a else 0x1674),self.pmu+8*int(not owner))
        self.w(self.ary,bytes(self.sz*256))
        for k in range(8):
            i=(37*k+252)&255
            entry=self.ary+i*self.sz
            self.d(entry+8,i)
            self.d(entry+12,k&3)
            self.d(entry+16,32)
            self.d(entry+(48 if a else 40),24)
            self.byte(entry+(80 if a else 64),k>>2)
            self.put(entry+(104 if a else 76),self.cb if has_cb else 0)
            self.put(entry+(112 if a else 80),entry)
        for _ in range(2):
            self.call(0x396280 if a else 0x72bad0,self.g,self.pmu)
            self.events.append("end")
        return list(self.events),[self.i(self.ary+i*self.sz+12) for i in range(256)]
    def parameter(self,die):
        self.setlate(die)
        if self.wide:
            sp=self.frame(r10=self.sec)
            self.step(0x37e832,0x37e83a)
            return self.i(sp+0x2c)
        sp=self.frame(ecx=self.sec)
        self.step(0x71698b,0x716993)
        return self.i(sp+0x1c)
    def query(self,v):
        self.d(self.pmu+12,v)
        if self.wide:
            self.frame(rbx=self.pmu,rbp=1,rdi=0)
            self.step(0x1e72c,0x1e741)
            return self.readreg("r12d")
        sp=self.frame(esi=self.pmu)
        self.d(sp+20,1)
        self.step(0x43dfe3,0x43dffc)
        return self.i(sp+20)
def verify(old,new,moved,meta):
    pair=[Reset(pe,moved,int(meta["dpu"]["provider"],16)) for pe in (old,new)]
    n=0
    for die,owner,cb in product((0,2,7,8),(False,True),(False,True)):
        x,y=[s.cancel(die,owner,cb) for s in pair]
        check(x==y,("reset",die,owner,cb,x[0],y[0]))
        if owner and cb and die in (7,8):
            check(len([k for k in y[0] if k[0]=="notice"])==4,"notification after cancellation")
            check(len([k for k in y[0] if k[0]=="free"])==24,"payload release count")
        n+=1
    for die in (2,7,8):
        check([s.parameter(die) for s in pair]==[12 if die>6 else 15]*2,"WPR config")
    for v in list(range(256))+[0x10006,0x10014,0x1001e,U]:
        check([s.query(v) for s in pair]==[int(v in (6,10,20,30))]*2,("discovery",v))
    return dict(reset=n,parameter=3,query=260)
