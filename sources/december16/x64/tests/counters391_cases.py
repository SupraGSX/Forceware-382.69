from calls391 import Calls,check
from itertools import product
from struct import pack

SITES=((0x3b4513,0x7451c0,0x7451c6,0,"esi"),
       (0x3bb91f,0x74b68a,0x74b690,0,"edi"),
       (0x3bba38,0x74b75e,0x74b764,0,"edi"),
       (0x4b63e0,0x81a2b0,0x81a2b5,12,"eax"),
       (0x4b64f0,0x81a373,0x81a379,16,"eax"),
       (0x4b685d,0x81a616,0x81a61b,12,"eax"),
       (0x4b6a8d,0x81a808,0xefb3ff,0,"eax"))

class Counters(Calls):
    def trial(self,die,which,n=3,fault=0,fw=0,err=0):
        self.init(die,fault,fw,err)
        u=(24,26,26,17,17,17,17)[which]
        length=(28,5,5,28,5,36,5)[which]
        op=(10,8,9,0,1,2,3)[which]
        c=self.cmd
        self.w(c,bytes((u,length,0,0,op,n if not which else 1,6,7)))
        self.d(c+8,0x87456)
        self.w(c+32,bytes((n,35,2,0)))
        self.byte(self.pmu+(0xb3c if self.wide else 0x6d0),n)
        if fault==10:self.byte(c+4,0xff)
        if fault==11:self.byte(c+1,6)
        if fault==12:self.byte(c+5,2)
        if fault==13:self.byte(c+3,3)
        region=which in (0,3,5)
        if region:
            self.w(self.desc,self.region(self.data,8 if which==5 else 4,n*(3 if which==0 else 12)+int(fault==14),int(fault==15)))
        params=(self.g,self.pmu,c,self.reply if fault==16 else 0,
            self.desc if region!=(fault==17) else 0,1 if fault!=18 else 2,
            self.notify if (which<3)!=(fault==19) else 0,self.priv if fault==20 else 0,self.hdl,self.timer)
        rc=self.invoke(SITES[which],params,not which)
        self.finish()
        return rc,list(self.events)

def verify(x,p,moved,meta):
    pair=[Counters(z,moved,meta) for z in [x,p]]
    def compare(*case):
        a,b=[m.trial(*case) for m in pair]
        check(a==b,("PERFMON",case,a,b))
    sizes=basic=completion=0
    for die,k,fault in product((6,7,8),range(7),range(21)):
        compare(die,k,3,fault)
        basic+=1
    for die,k,n in product((7,8),(0,3,5),(0,1,2,10,11,63,64,65,255)):
        compare(die,k,n)
        sizes+=1
    for k,fw in product(range(7),range(256)):
        compare(7+k%2,k,3,0,fw,0)
        completion+=1
    for die,k,err in product((6,7,8),range(7),(31,81,0xc0000022)):
        compare(die,k,2,0,0,err)
        completion+=1
    return dict(inputs=basic,sizes=sizes,completion=completion)
