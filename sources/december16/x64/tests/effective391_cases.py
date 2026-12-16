"""Clock coordinates across public, effective and firmware curve callers."""
from struct import pack
from itertools import product
from falcon import Machine,U,check

class Limits(Machine):
    def __init__(self,pe,moved,meta):
        super().__init__(pe,moved,int(meta["dpu"]["provider"],16))
        a=self.wide
        self.c=self.mem+0x6000
        self.domain=self.mem+0x9800
        self.point=self.mem+0xa000
        self.list=self.mem+0xb000
        self.perf=self.mem+0xc000
        self.state=self.perf+(0xaf0 if a else 0x598)
        self.out=self.mem+0x10000
        self.tab=self.c+(0x27c0 if a else 0x1ee0)
        self.put(self.g+(0x1e70 if a else 0x1634),self.c)
        self.put(self.tab+8,self.list)
        self.put(self.tab+(0x68 if a else 0x40),self.stub(self.domain_get,2))
        self.put(self.c+(0x2ec8 if a else 0x22b4),self.stub(self.vf_get,2))
        self.put(self.c+(0x2e0 if a else 0x174),self.stub(self.domain_id,2))
        self.put(self.domain+8,self.stub(self.is_type,3))
        self.put(self.domain+(0x118 if a else 0xa8),self.stub(self.validate,5))
        self.put(self.domain+(0x128 if a else 0xb0),self.stub(self.vf_id,4))
        self.put(self.point+(0xd0 if a else 0x78),self.stub(self.point_adjust,4))
        self.h(0x3cdf70 if a else 0x75ab90,self.map_id,4)
        self.h(0x616c0 if a else 0x477860,lambda x,y:0,2)
        self.quant=self.stub(self.adjust,6)
        self.other=self.stub(self.foreign,6)
        self.query_fn=0x3d1200 if a else 0x75d4d0
        self.h(0x1d3c00 if a else 0x5b0980,self.emit,3)
    def emit(self,x,y,n):
        check(x==self.out and y==self.domain,"memory script operands")
        self.events.append(n&U)
    def delay(self,die,flag):
        self.setlate(die)
        self.byte(self.c+(0xed3 if self.wide else 0x7ab),flag)
        self.call(0x2742d0 if self.wide else 0x6365f0,self.g,self.c,self.out,self.domain)
        return tuple(self.events)
    def domain_get(self,h,i):
        check(h==self.tab and i&255==self.idx,"clock domain")
        self.events.append("domain")
        return self.domain
    def domain_id(self,c,mask):
        check(c==self.c and mask&U==0x40,"public domain mask")
        self.events.append("id")
        return 17
    def is_type(self,g,d,t):
        check((g,d,t&255)==(self.g,self.domain,3),"domain class")
        return 1
    def map_id(self,g,p,id,dst):
        check((g,p,id&255)==(self.g,self.perf,self.identifier),"state domain")
        self.d(dst,2)
        return 0
    def vf_get(self,h,i):
        check(h==self.c+(0x2e60 if self.wide else 0x2274) and i&255==4,"point")
        return self.point
    def vf_id(self,g,d,mhz,mode):
        check(g==self.g and d==self.domain and not(mode&255),"VF selection")
        self.events.append(("select",mhz&65535))
        return 4
    def validate(self,g,d,f,x,y):
        check(g==self.g and d==self.domain,"validate")
        self.events.append(("validate",self.i(f)&65535,x&255,y&255))
        return 0
    def point_adjust(self,g,v,d,f):
        check(g==self.g and d==self.domain and v==self.point,"point owner")
        self.events.append(("point",self.i(f)&65535))
        if self.mode=="point-error":return 0x31
        self.w(f,pack("<H",self.i(f)&65535))
        return 0
    def adjust(self,g,d,f,x,y,z):
        check((g,d)==(self.g,self.domain),"normalize domain")
        before=self.i(f)&65535
        self.events.append(("adjust",x&255,y&255,z&255,before))
        self.w(f,pack("<H",(before+76)&65535))
        if self.mode=="first" and len(self.events)==2:return 0x61
        if self.mode=="second" and len(self.events)==3:return 0x37
        return 0
    def foreign(self,g,p,s,i,out,normalize):
        check((g,p,s,i&U,out)==(self.g,self.perf,self.state,self.idx,self.out),"other caller")
        self.events.append(("foreign",normalize&255))
        return 0
    def configure(self,die,mode):
        a=self.wide
        self.setlate(die)
        self.mode=mode
        if mode=="provider":self.put(self.sec+(0x370 if a else 0x1bc),self.base+0x1280)
        i=self.idx=3
        c,d,p=self.c,self.domain,self.point
        self.d(self.tab,0 if mode=="mask" else 1<<i)
        self.put(self.list+i*self.p.ptr,d)
        self.byte(d,5 if mode=="slave" else 4)
        self.identifier=31 if mode=="other" else 17
        self.byte(d+(0x48 if a else 0x2c),self.identifier)
        self.d(d+(0xd8 if a else 0x7c),0 if mode=="zero" else 76000)
        self.d(d+(0xdc if a else 0x80),0)
        self.d(c+(0x2c2c if a else 0x2150),0)
        self.byte(c+(0x2c2a if a else 0x214e),1)
        self.byte(c+(0x2c2b if a else 0x214f),0)
        self.byte(p+(0x68 if a else 0x3c),1)
        self.d(p+(0x70 if a else 0x44),0)
        self.put(d+(0x110 if a else 0xa4),self.quant if mode=="custom" else self.base+(0x4da2f0 if a else 0x837a40))
        self.put(d+(0x158 if a else 0xc8),self.base+(0x4da760 if a else 0x837d90))
        self.w(self.out-4,b"\xa6"*0x50)
    def bounds(self,die,mode,route):
        a=self.wide
        self.configure(die,mode)
        self.w(self.state+2*36+(0x5c if a else 0x40),pack("<II",1215000,21))
        self.w(self.state+24*self.idx+(0x594 if a else 0x578),pack("<4I",354000,31,3898000,41))
        args=self.g,self.perf,self.state,self.idx,self.out,int(route=="effective")
        if route in ("curve","alternative"):
            fn=self.other if route=="alternative" else self.base+self.query_fn
            if a:
                self.put(self.state+0x898,fn)
                sp=self.frame(rcx=self.g,rdx=self.perf,r8=self.state,r9=self.idx,r13=self.state)
                self.put(sp+32,self.out)
                self.byte(sp+40,0)
                self.advance(0x3d857b,0x3d8582)
            else:
                sp=self.frame(edx=fn)
                self.w(sp,pack("<6I",*args))
                self.advance(0x763295,0x76329b,24)
        else:check(self.call(self.query_fn,*args)==0,"limits result")
        check(self.r(self.out-4,4)==self.r(self.out+24,4)==b"\xa6"*4,"bounds guard")
        return tuple(self.events),self.r(self.out,24)
    def public(self,die,mode,typ):
        self.configure(die,mode)
        a=self.wide
        self.d(self.state+(0x48 if a else 0x2c),0 if mode=="client" else 0x400)
        row=self.out
        self.d(row,0x40)
        self.byte(row+8,typ)
        self.d(row+12,0 if mode=="empty" else 278000)
        self.d(row+16,65536000 if mode=="overflow" else 3822000)
        if a:
            sp=self.frame(r14=self.g,rdi=self.perf,rbx=row+4,ecx=4)
            self.d(sp+0xb0,0)
            start=0x158af2
            ok,fail=0x158af8,0x158b12
        else:
            sp=self.frame(esi=self.perf,edi=row+0x20)
            self.d(sp+0x4c,self.g)
            self.d(sp+0x50,0)
            self.d(sp+0x28,4)
            start=0x546685
            ok,fail=0x54668a,0x54669f
        if ok not in self.stops:self.stop_at((ok,fail))
        result=self.run(start)-self.base
        check(result in (ok,fail) and self.rr(self.sp)==sp,"public return")
        if result==ok:
            check(self.readreg("ecx" if a else "eax")==5,"loop index")
        return (self.rr(self.ax)&U if result==fail else 0),tuple(self.events),self.r(row,44)
def verify(old,new,moved,meta):
    tests=[Limits(p,moved,meta) for p in (old,new)]
    results={}
    for name,choices in (("delay",((0,2,7,8),(0,1))),("bounds",((0,2,7,8),
            ("normal","provider","slave","zero","other","point-error","custom"),
            ("nominal","effective","curve","alternative"))),
            ("public",((2,7,8),("provider","slave","normal","client","mask","empty","overflow",
                                 "first","second","other"),(0,2,3,4)))):
        results[name]=0
        for case in product(*choices):
            x,y=[getattr(t,name)(*case) for t in tests]
            check(x==y,(name,case,x,y))
            if name=="bounds" and case==(8,"normal","effective"):
                check(int.from_bytes(y[1][:4],"little")==278000,"effective minimum")
            if name=="public" and case==(7,"normal",2):
                check(int.from_bytes(y[2][12:16],"little")==354000,"nominal minimum")
            results[name]+=1
    return results
