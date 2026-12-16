from calls391 import Inline,U,check
from itertools import product
from struct import pack

class Buffer(Inline):
    def __init__(self,pe,moved,meta):
        super().__init__(pe,moved,meta)
        self.obj=self.mem+0xf000
        self.put(self.pmu+(0xa80 if self.wide else 0x638),self.obj)
    def delivery(self,g,msg,ctx,seq,rc):
        check((g,ctx,seq&U)==(self.g,0,0x15745),"table callback identity")
        self.events.append(("callback",self.r(msg,12) if msg else b"",rc&U))
    def submit(self,sync,g,p,c,r,d,q,callback,ctx,seq,t):
        if c==self.cmd:return super().submit(sync,g,p,c,r,d,q,callback,ctx,seq,t)
        check((g,p,q&U,ctx,seq,t)==(self.g,self.pmu,1,self.heap,self.hdl,self.timer),"buffer identity")
        check(self.live and callback and not sync,"buffer lifetime")
        if self.op:
            check(not r and self.r(d,self.half*2)==self.region(self.ptr(d),4,48)+bytes(self.half),"table descriptor")
            self.events.append(("table",self.r(c,28),self.r(self.ptr(d),48)))
        else:
            ptr=self.descriptor(c,r,d)
            self.byte(ptr+3,self.fw)
        if not self.error or self.inline:
            self.w(self.ack,pack("<3I",0xc04 if self.fault!=2 else 0x304,int(self.fault==3),0 if self.fault==4 else 0x117))
            args=(g,self.ack if self.fault!=5 else 0,ctx,0x15745,0x46 if self.fault==6 else 0)
            if self.inline:self.interrupt_call(callback,*args)
            else:self.deferred=callback,args
        return self.error
    def trial(self,die,op,fault,inline,err,fw):
        self.init(die,fault,fw,err)
        self.inline=inline
        self.deferred=None
        self.op=op
        self.w(self.cmd,pack("<7I",4+((28 if op else 20)<<8),op,0xba004000,0x7721,0x124,0,0))
        self.w(self.obj+8,pack("<Q",0x100000001 if fault==7 else 0 if fault==8 else 0x3000))
        self.w(self.data,pack("<8I",0,0,0x2000,0,1,0x2000,0x1000,0))
        if fault==9:self.d(self.data+16,255)
        if fault==10:self.d(self.data+24,0x1001)
        if fault==11:self.d(self.data+20,U)
        if fault==12:self.d(self.data,1)
        self.w(self.desc,self.region(self.data,4,32+int(fault==13)))
        params=(self.g,self.pmu,self.cmd,0,self.desc if op else 0,1,self.notify if op else 0,0,self.hdl,self.timer)
        rc=self.invoke((0x39ba47,0x73041b,0x730421,0,"esi") if op else (0x39b711,0x730190,0x730196,0,"esi"),params)
        if self.deferred:
            check(self.live,"buffer early free")
            cb,args=self.deferred
            self.call(cb-self.base,*args)
        check(not self.live,"buffer leak")
        return rc,list(self.events)

def verify(x,p,moved,meta):
    pair=[Buffer(z,moved,meta) for z in (x,p)]
    n=0
    for case in product((6,7,8),range(2),range(14),range(2),(0,0x51),(0,0x18)):
        a,b=[m.trial(*case) for m in pair]
        check(a==b,("buffer",case,a,b))
        n+=1
    return n
