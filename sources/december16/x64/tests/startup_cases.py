"""Run the final first-load failure path with owned and foreign PMU surfaces."""
from itertools import product
from surface_cases import Surfaces,check,API,U

class Startup(Surfaces):
    def __init__(self,pe,moved,meta):
        super().__init__(pe,moved,meta)
        a=self.wide
        self.state=self.pmu+(0xa70 if a else 0x628)
        self.det=API['xp_detach_pmu'] if a else 0x72f010
        self.h(self.det,self.detach,3)
        if a:self.h(API["xp_first_load"],self.load,2)

    def load(self,g,flags):
        check(g==self.g and flags&U==self.flags,"native first-load inputs")
        self.loads+=1
        return self.status

    def detach(self,g,p,force):
        check((g,p,force&255)==(self.g,self.pmu,1),"native detach args")
        self.events.append("detach")
        if self.issue=="detach":return 0x61
        if self.issue!="retained":self.d(self.state,0)
        return 0

    def test(self,die,status,flags,issue):
        if not hasattr(self,"saved"):
            self.reset(7,0,0,None)
            check(self.argv()[0]==0,"create real surface")
            self.saved=self.r(self.table,self.stride*16),self.r(self.o,0x60)
        self.w(self.table,self.saved[0])
        self.w(self.o,self.saved[1])
        self.setlate(die)
        self.issue=issue
        self.fail=issue
        self.flags=flags
        self.status=status
        self.loads=0
        a=self.wide
        self.d(self.g+(0xcb0 if a else 0x714),0x110 if issue=="family" else 0x130)
        self.byte(self.g+(0x946 if a else 0x4ce),issue=="skip")
        self.put(self.g+(0x1ef0 if a else 0x1674),0 if issue=="no-pmu" else self.pmu)
        self.put(self.pmu+(0x3b8 if a else 0x1e0),self.base+self.det+(issue=="other-method"))
        self.d(self.state,2 if issue=="state" else 3)
        if issue=="no-sec":self.put(self.g+(0x1fc8 if a else 0x16e0),0)
        if issue=="provider":self.put(self.sec+(0x370 if a else 0x1bc),self.base+0x12340)
        if issue=="busy":self.d(self.table+(8 if a else 4),1)
        if issue=="unbound":self.d(self.table+(12 if a else 24),0)
        for i,name in enumerate(("gpu","pmu","obj")):
            if issue==name:self.put(self.table+(16+i*8 if a else 8+i*4),0)
        slot=self.table
        if issue=="last":
            slot+=15*self.stride
            self.w(slot,self.r(self.table,self.stride))
            self.w(self.table,bytes(self.stride))
        if issue=="absent":self.put(slot,0)
        if a:
            self.frame(rcx=self.g,rdx=flags,rdi=self.g)
            self.advance(0x4bcbc,0x4bcc1)
            check(self.loads==1,"load count")
        else:
            sp=self.frame(esi=self.g,edi=status)
            self.d(sp+16,self.base+0x464f34)
            self.d(sp+20,self.g)
            self.d(sp+24,flags)
            self.advance(0x49c211,0x49c216,12)
        check(self.rr(self.ax)&U==status,"first-load result changed")
        return tuple(self.events),self.i(self.state),bool(self.ptr(slot))

def verify(old,new,moved,meta):
    tests=[Startup(p,moved,meta) for p in (old,new)]
    count=0
    for case in product((0,2,7,8),(0,0x31,0x80000421),(0,4),
               ("ok","last","family","skip","no-pmu","other-method","state","no-sec",
                "provider","busy","unbound","gpu","pmu","obj","absent","detach",
                "retained","unbind","free","destroy")):
        x,y=[t.test(*case) for t in tests]
        check(x==y,(case,x,y))
        if case[0] in (7,8) and case[1] and not case[2]:
            if case[3] in ("ok","last"):
                check(y==(("detach","unmap","unbind","free","destroy"),0,False),y)
            if case[3] in ("detach","retained"):
                check(y==(("detach",),3,True),y)
        count+=1
    return dict(cases=count)
