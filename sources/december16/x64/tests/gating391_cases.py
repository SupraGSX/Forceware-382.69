"""Exercise the early GPU constructor, read-only identity and real XP lookups."""
from falcon import Machine,check,U
import providers as pr
from itertools import product
from images import digest

class Lookup(Machine):
    def __init__(self,pe,moved,meta):
        super().__init__(pe,moved,int(meta["dpu"]["provider"],16))
        self.tabs=pr.registration(self)
        self.read=self.stub(self.boot,4)
        self.dst=self.mem+0xd000
    def boot(self,g,z,t,reg):
        check((g,z&U,t&U,reg&U)==(self.g,0,0,0),"read-only BOOT_0")
        self.events.append("read")
        return self.value
    def select(self,die,early):
        self.w(self.g,bytes(0x8000))
        if not early:self.setlate(die)
        table=self.tabs[0x3b if die==7 else 0x3c]
        p=self.p.ptr
        out=self.mem+0x9000
        self.call(self.ptr(table+27*p)-self.base,self.g,out)
        self.lookup=[self.ptr(out+i*p)-self.base for i in (24,28)]
        self.put(self.g+(0x720 if self.wide else 0x390),self.base+(0x249c00 if self.wide else 0x60f970))
        return self.lookup
    def query(self,sh,base,fam,die,boot):
        a=self.wide
        self.d(self.g+(0xcb0 if a else 0x714),fam)
        self.d(self.g+(0xcac if a else 0x710),die)
        self.value=boot
        self.put(self.g+(0x3b8 if a else 0x1dc),self.read if boot is not None else 0)
        self.put(self.dst,0xdeadbeef)
        self.events.clear()
        n=self.call(self.lookup[sh],self.g,base,self.dst)&U
        ptr=self.ptr(self.dst)
        check(0<=n<=53,"descriptor count")
        if n:
            check(self.base<=ptr<self.base+self.p.size,"descriptor pointer")
            result=digest(self.r(ptr,n*(12 if sh else 8)))
        else:result=ptr==0xdeadbeef
        return n,result,len(self.events)

def verify(old,new,moved,meta):
    t=[Lookup(p,moved,meta) for p in (old,new)]
    bases=sorted({new.num(a+i*24) for a,n in ((0x92b580,15),(0x92b160,18)) for i in range(n)}|{U})
    count=0
    for die in (7,8):
        for c in t:
            after=c.select(die,False)
            check(c.select(die,True)==after,"uninitialized GPU object")
        for case in product((0,1),bases,((0x130,7,0),(0x130,8,0),(0x130,6,0x13700000),
               (0x110,7,0x13800000),(0,8,0x13800000),(0x130,0,0x13700000),
               (0,0,None),(0,0,0),(0,0,0x9370000a),(0,0,0x138000a1),(0,0,0x13400000))):
            sh,base,identity=case
            x,y=[c.query(sh,base,*identity) for c in t]
            check(x==y,(case,x,y))
            count+=1
    return dict(queries=count,groups=len(bases))
