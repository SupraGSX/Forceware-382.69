"""Compare per-adapter PMGR LOAD and UNLOAD against the original 11-9."""
from calls391 import Inline,check,U
from struct import pack
from itertools import product

class Power(Inline):
    def __init__(self,pe,moved,meta):
        super().__init__(pe,moved,meta)
        a=self.wide
        self.power=self.mem+0xe000
        self.flags=self.power+(0xce0 if a else 0x6a8)
        self.state=self.power+(0xcc8 if a else 0x69c)
        self.put(self.g+(0x2b8 if a else 0x15c),self.stub(self.start,4))
        self.put(self.pmu+(0x360 if a else 0x1b4),self.stub(self.wait,4))
        self.h(0x616c0 if a else 0x477860,lambda *_:0,2)
    def start(self,g,z,t,val):
        check(g==self.g and not (z&U or val&U),"power timer")
        self.tm=t
        self.w(t,b"\x39"*24)
        self.events.append("timer")
    def wait(self,g,p,h,t):
        check(t==self.tm and (g,p)==(self.g,self.pmu),"wait")
        self.events.append("wait")
        return self.error
    def native(self,g,p,c,r,d,q,cb,arg,h,t):
        if c==self.cmd or self.unload:
            self.events.append(("stock",self.r(c,2),self.r(c+4,1),q&U))
            return self.error
        check((g,p,q&U,arg,h,t)==(self.g,self.pmu,1,self.heap,self.hdl,self.timer) and self.live,"load")
        x=self.descriptor(c,r,d)
        if self.error and self.fault!=13:return self.error
        self.respond(x,r)
        if self.fault==10:self.byte(x+12,1)
        args=(g,0 if self.fault==8 else r,arg,0x15745,0x46 if self.fault==9 else 0)
        if self.fault in (11,13):self.interrupt_call(cb,*args)
        else:self.later=(cb,args)
        return self.error
    def synchronous(self,g,p,c,r,d,q,cb,arg,h,t):
        check((g,p,q&U,cb,arg,t)==(self.g,self.pmu,1,0,0,self.tm),"unload")
        x=self.descriptor(c,r,d)
        self.respond(x,r)
        return self.error
    def delivery(self,g,r,arg,seq,status):
        check(g==self.g and arg==0 and (seq&U)==0x15745,"load result")
        self.events.append(("complete",self.r(r,6),status&U))
    def trial(self,die,unload,f,fw=0):
        self.init(die,f,fw,0x56 if f in (12,13) else 0)
        self.unload=unload
        self.later=None
        a=self.wide
        self.put(self.g+(0x1f98 if a else 0x16c8),self.power if f!=14 else 0)
        self.byte(self.g+(0x965 if a else 0x4ed),int(f==15))
        self.w(self.state,bytes((int(f!=16),9,1)))
        self.w(self.flags,b"\1"*16)
        if 17<=f<=20:self.byte(self.flags+2*(1,2,4,5)[f-17]+1,0)
        if unload:
            if a:rc=self.call(0x3888f0,self.g,self.power)
            else:
                self.reg(esi=self.g)
                rc=self.call(0x71fb20,self.power)
        else:
            self.w(self.cmd,bytes((24,5,0,0,6+int(f==21))))
            args=(self.g,self.pmu,self.cmd,self.reply if f==22 else 0,self.desc if f==23 else 0,1,0 if f==24 else self.notify,int(f==25),self.hdl,self.timer)
            rc=self.invoke((0x388c25,0x71fd99,0x71fd9f,0,"edi"),args)
        if self.later:
            check(self.live,"queued power state")
            cb,args=self.later
            self.call(cb-self.base,*args)
        check(not self.live,"power context")
        return rc&U,list(self.events),self.r(self.state,3),self.r(self.flags,16)
def verify(x,p,moved,meta):
    pair=[Power(pe,moved,meta) for pe in (x,p)]
    n=0
    def compare(*case):
        nonlocal n
        a,b=(c.trial(*case) for c in pair)
        check(a==b,("PMGR",case,a,b))
        n+=1
        return a
    for case in product((6,7,8),(False,True),range(26)):compare(*case)
    for unload,fw in product((False,True),range(256)):
        rc,events,state,_=compare(7,unload,0,fw)
        if unload:check(state[2]==int(rc!=0),"power state cleared on failure")
        else:check(events[-2][1][5]==int(events[-2][2]==0),"load completion")
    return n
