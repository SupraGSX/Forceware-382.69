from calls391 import Calls,U,check
from struct import pack
from itertools import product

class Voltage(Calls):
    def __init__(self,pe,moved,meta):
        super().__init__(pe,moved,meta)
        a=self.wide
        self.volt=self.mem+0xe000
        self.put(self.g+(0x1eb8 if a else 0x1658),self.volt)
        self.put(self.volt+(0x228 if a else 0x118),self.stub(self.rail,3))
        self.put(self.volt+(0x2f8 if a else 0x180),self.stub(self.policy,3))
    def policy(self,g,v,index):
        check((g,v,index&255)==(self.g,self.volt,1),"policy lookup")
        self.events.append("policy")
        return 3 if self.fault!=21 else 255
    def rail(self,g,v,index):
        check((g,v)==(self.g,self.volt),"rail lookup")
        self.events.append(("rail",index&255))
        return 255 if self.fault==22 else (index&255)^2
    def unit(self,die,kind):
        self.setlate(die)
        a=self.wide
        offset=(0x5c0,0x7d8,0x9f8) if a else (0x2f4,0x410,0x530)
        address=self.volt+offset[kind]
        self.d(address-1,0x66ab2255)
        if a:
            site=(0x3b04aa,0x3ae747,0x3ad83e)[kind]
            self.frame(rcx=self.g,rbx=self.volt)
        else:
            site=(0x74199f,0x740102,0x73f440)[kind]
            self.frame(ebx=self.g,esi=self.volt,edi=self.volt)
        self.step(site,site+7)
        return self.i(address-1)
    def trial(self,die,op,n,fault,fw,error):
        self.init(die,fault,fw,error)
        src=self.data
        self.w(src,bytes(396))
        self.byte(src,op)
        if op:
            self.byte(src+4,3 if op==2 else 0)
            self.byte(src+8,n)
            for i in range(min(n,32)):
                self.w(src+12+i*12,pack("<3I",i,968750+i*125,765625))
        self.d(self.volt+(0x5a0 if self.wide else 0x2e0),U if fault!=17 else 1)
        self.d(self.volt+(0x9d8 if self.wide else 0x51c),8 if fault!=18 else 2)
        if fault==10:self.byte(src+6,2)
        if fault==11:self.byte(src+4,9)
        if fault==12:self.byte(src+9,5)
        if fault==13:self.d(src+16,0)
        if fault==14:self.d(src+16,654321)
        if fault==15:self.d(src+20,0)
        if fault==16:self.d(src+24,0)
        if fault==19:self.byte(src+395,1)
        if fault==20:self.byte(src+13,3)
        self.w(self.cmd,bytes([29,28,0,0,1]))
        self.w(self.desc,self.region(src,4,396)*2)
        self.byte(self.reply+1,48 if fault!=23 else 0)
        args=(self.g,self.pmu,self.cmd,self.reply,self.desc,1,0,0,self.hdl,self.timer)
        rc=self.invoke((0x3a9bf1,0x73c056,0x73c060,0,"esi"),args,True)
        return rc,list(self.events),self.r(src,396)
def verify(x,p,moved,meta):
    pair=[Voltage(pe,moved,meta) for pe in (x,p)]
    for die,k in product((2,6,7,8),range(3)):
        a,b=[c.unit(die,k) for c in pair]
        check(a==b==0x66ab0055+((14 if die>=7 else 29)<<8),"service selection")
    n=0
    def compare(*case):
        nonlocal n
        a,b=[c.trial(*case) for c in pair]
        check(a==b,("voltage",case,a[:2],b[:2]))
        n+=1
    for die,op,length,fault in product((6,7,8),range(4),(0,1,2,32,33),range(24)):
        compare(die,op,length,fault,0,0)
    for op,fw in product((0,1,2),range(256)):
        compare(7,op,2,0,fw,0)
    for die,op in product((7,8),range(3)):compare(die,op,3,0,0,0x51)
    return dict(groups=12,requests=n)
