"""Simulate delayed and in-stack PMU completion at the original curve site."""
from board391_cases import Board,compare,U,check
from struct import pack
from itertools import product

class Curve(Board):
    def delivery(self,g,msg,arg,seq,rc):
        check((g,arg,seq&U)==(self.g,self.group_id,0x15745) and self.live,"curve completion identity")
        if self.group_id:check(self.i(self.busy)==1,"lease released before callback")
        self.events.append(("reply",self.r(msg,8) if msg else None,rc&U))
    def synchronous(self,*args):return self.handle(True,*args)
    def native(self,*args):return self.handle(False,*args)
    def handle(self,sync,g,p,c,r,d,q,cb,context,seq,t):
        check((g,p,seq,t)==(self.g,self.pmu,self.hdl,self.timer),"curve caller")
        if c==self.cmd:
            self.events.append(("native",sync,q&U))
            return 0x45
        check(sync==self.block and (q&U)==1 and cb and self.live and context==self.heap,"curve dispatch")
        f=self.fault
        if self.group_id:
            check(self.i(self.busy)==1,"surface lock")
            x=self.descriptor(c,r,d)
            self.respond(x,r)
            if f==10:self.byte(x+12,1)
            if f==11:self.byte(x+13,1)
        else:
            data=self.ptr(d)
            check(not r and self.r(d,self.half*2)==self.region(data,4,324)+bytes(self.half),"runtime layout")
            self.events.append(("runtime",self.r(c,28),self.r(data,324)))
            r=self.ack
            self.w(r,bytes((0 if f==2 else 19,5 if f==3 else 8,0,0,int(f==4),int(f!=5))))
        args=(g,0 if f==8 else r,context,0x15745,0x46 if f==9 else 0)
        if f==12:return 0x51
        if f==14 or (not sync and f!=13):self.later=(cb,args)
        else:self.interrupt_call(cb,*args)
        return 0x32 if f==13 else 0
    def trial(self,die,group,sync,f,fw=0):
        self.begin(die,19,group,self.perf+0x6180,0x1a10,0x36308,0x6210,False,f,fw,0)
        self.group_id=group
        self.block=sync
        a=self.wide
        s=self.buf
        if group:
            self.w(s,pack("<4BIB",1,0,32,0,0x80000009,16))
            for j in (0,3,31):
                row=s+16+208*j
                self.d(row,3)
                self.w(row+4,bytes(range(1,205)))
            if f==15:self.byte(s,2)
            if f==16:self.byte(s+2,17)
            if f==17:self.byte(s+8,17)
            if f==18:self.d(s+4,0)
            if f==19:self.d(s+16,7)
            if f==20:self.byte(s+8,0)
        else:
            self.w(s,bytes(range(256))*2)
            self.byte(self.clk+(0x29d8 if a else 0x1ffc),{15:0,16:17,17:4}.get(f,16))
            self.d(self.v+(0x5a0 if a else 0x2e0),0 if f==18 else 0x80402402)
            if f==19:self.d(s+0x110,0)
        self.w(self.cmd,bytes((19,28,0,0,int(f==25),0,0,2 if f==26 else group)))
        n=(208 if group else 452)+int(f==27)
        self.w(self.desc,self.region(s,4,n,(0x1a10 if group else 0)+int(f==28))+
               self.region(0,0,int(f==29)))
        args=(self.g,self.pmu,self.cmd,self.reply if f==30 else 0,self.desc,1,
              self.notify if f!=31 else 0,group+int(f==32),self.hdl,self.timer)
        before=self.r(s,0x1a10)
        if a:
            pos=0x3d8ecb if sync else 0x3d8ed3
            rc=self.invoke((pos,0,0,0,""),args,sync)
        else:
            sp=self.frame(eax=self.sync if sync else self.send)
            self.w(sp,pack("<11I",*args,0x11335577))
            self.advance(0x763af1,0x763af6,44)
            check(self.readreg("ebx")==0x11335577,"curve pop")
            rc=self.readreg("esi")
        if self.later:
            check(self.live and self.i(self.busy)==(group or int(f==22)),("early release",die,group,sync,f,self.live,self.i(self.busy)))
            self.events.append("late")
            cb,args=self.later
            self.call(cb-self.base,*args)
        check(not self.live and self.i(self.busy)==int(f==22),"curve cleanup")
        check(before==self.r(s,0x1a10),"curve mutated source")
        check(self.r(self.dst-8,8)==self.r(self.dst+self.n,8)==b"\xa3"*8,"curve bounds")
        return rc,list(self.events),before,self.r(self.dst,self.n)
def verify(x,p,moved,meta):
    pair=[Curve(pe,moved,meta) for pe in (x,p)]
    n=0
    for case in product((6,7,8),(0,1),(False,True),range(33)):
        a,b=(c.trial(*case) for c in pair)
        compare(case,a,b)
        if case[0]>=7 and not case[3]:
            check(a[0]==0 and ("reply",bytes((19,8,0,0,0,1,0,0)),0) in a[1],("valid curve",case,a[0]))
        n+=1
    for fw in range(256):
        case=(7,1,True,0,fw)
        compare(case,*(c.trial(*case) for c in pair))
        n+=1
    return n
