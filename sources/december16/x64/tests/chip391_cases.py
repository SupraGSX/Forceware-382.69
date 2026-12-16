"""Compare actual XP solver and copy-engine transport routines at two bases."""
from itertools import product
from falcon import Machine,check,U

class Chip(Machine):
    def __init__(self,p,moved,meta):
        super().__init__(p,moved,int(meta["dpu"]["provider"],16))
        self.clk=self.mem+0x6000
        self.pll=self.mem+0x8000
        self.put(self.g+(0x380 if self.wide else 0x1c0),self.stub(self.mmio,5))
        self.put(self.clk+(0x1e0 if self.wide else 0xf4),self.stub(self.attr,3))

    def mmio(self,g,x,y,reg,value):
        check(g==self.g and x&U==y&U==0,"MMIO owner")
        self.events.append((reg&U,value&U))
        return 0xe000+len(self.events)

    def ce(self,die,family,mode):
        self.setlate(die)
        self.d(self.g+(0xcb0 if self.wide else 0x714),family)
        if mode=="foreign":self.put(self.sec+(0x370 if self.wide else 0x1bc),self.base+0x1423)
        if mode=="early":self.put(self.g+(0x1fc8 if self.wide else 0x16e0),0)
        r=self.call(0x307920 if self.wide else 0x6b23f0,self.g,self.clk)
        check(r==0xe000+len(self.events),"CE return")
        return list(self.events)

    def attr(self,c,idx,key):
        check(c==self.clk and idx&U==5 and key&U in (12+self.vco,14+self.vco),"PLL attribute")
        self.events.append(key&U)
        return 2 if key&U==12+self.vco else 255

    def sdm(self,die,family,vco,mode,n,frac):
        self.setlate(die)
        a=self.wide
        self.d(self.g+(0xcb0 if a else 0x714),family)
        self.put(self.g+(0x1e70 if a else 0x1634),0 if mode=="owner" else self.clk)
        self.vco=vco
        self.d(self.pll,5)
        self.d(self.pll+0x34,vco)
        self.d(self.pll+0x1c,0x8000 if mode=="dfs" else 0)
        args=self.g,self.clk,0 if mode=="null" else self.pll
        expected=((n<<13)+frac+4096)&U
        if a:
            sp=self.frame(esi=n,r8d=n<<13,r11d=frac&U,r9d=27000,r12d=27000,ebp=5,edx=0)
            for i,v in enumerate(args):self.put(sp+0x130+i*8,v)
            self.advance(0x2f5b0c,0x2f5b41)
            check(self.readreg("r8d")==expected*27000//(5<<13)&U,"post-normalization frequency")
            check(self.readreg("r11d")==self.i(sp+0x40),"saved SDM")
            return self.readreg("esi"),self.i(sp+0x40),tuple(self.events)
        sp=self.frame(ebx=n,ebp=n<<13,esi=frac&U)
        for i,v in enumerate(args):self.put(sp+0xc4+i*4,v)
        self.advance(0x6a3b9c,0x6a3ba3)
        check(self.readreg("ecx")==expected and self.readreg("ebp")==self.readreg("ebx")<<13,"x86 solver")
        return self.readreg("ebx"),self.readreg("esi"),tuple(self.events)

def verify(old,new,moved,meta):
    tests=[Chip(p,moved,meta) for p in (old,new)]
    a=b=0
    for case in product((0,2,4,6,7,8),(0x110,0x130),("normal","foreign","early")):
        x,y=[t.ce(*case) for t in tests]
        wanted=[(0x10402c,0x77777732),(0x104034,0xb0a)] if case==(8,0x130,"normal") else [
            (0x104034,0),(0x10402c,0x77777321),(0x104034,9)]
        check(x==y==wanted,(case,x,y))
        a+=1
    for case in product((7,8,4),(0x110,0x130),(0,1),("normal","owner","dfs","null"),
                        (2,3,10,254,255),(-30000,-4097,-4096,-1,0,4096,4097,30000)):
        x,y=[t.sdm(*case) for t in tests]
        check(x==y,(case,x,y))
        b+=1
    return dict(copy_engine=a,sdm=b,channels=channels(old,new,moved,meta))
class Channel(Chip):
    def __init__(self,p,moved,meta):
        import providers as pr
        super().__init__(p,moved,meta)
        _,methods=pr.initialize(self,pr.registration(self)[0x3c],50*4,8)
        self.fn=self.ptr(methods+p.ptr)-self.base
        self.h(0x615d0 if self.wide else 0x4777b0,self.log,2)
        self.put(self.g+(0x380 if self.wide else 0x1c0),self.stub(self.mmio,5))
        self.u.mem_map(self.mem+0x20000,0x30000)
        self.perf=self.mem+0x20000
        self.table=self.mem+0x6000
        self.put(self.perf+(0x26f18 if self.wide else 0x2553c),self.table)
    def log(self,x,y):
        check((x&U,y&U)==(0,1),"diagnostic arguments")
        self.events.append("log")
    def test(self,channel,flags):
        self.events.clear()
        self.d(self.table+28*channel,flags)
        check(self.call(self.fn,self.g,self.perf,channel)==0,"channel status")
        return tuple(self.events)

def channels(old,new,moved,meta):
    tests=[Channel(p,moved,meta) for p in (old,new)]
    count=0
    for flags in list(range(2048))+[U,0x88000000,0x100,0x140]:
        channel=(flags+1)%5
        x,y=[t.test(channel,flags) for t in tests]
        check(x==y,(flags,x,y))
        if flags==0x140:check(x==((0x10a504+16*channel,0x20020),),"GP108 mask")
        count+=1
    return count
