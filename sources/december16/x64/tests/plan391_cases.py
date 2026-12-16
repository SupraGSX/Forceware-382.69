"""Validate ratio rounding, the two pending plans and transition call sites."""
from falcon import Machine,check,U
from struct import pack
from itertools import product
from random import Random

class Plan(Machine):
    def __init__(self,pe,moved,meta):
        super().__init__(pe,moved,int(meta["dpu"]["provider"],16))
        a=self.wide
        self.perf=self.mem+0x20000
        self.u.mem_map(self.perf,0x30000)
        self.put(self.g+(0x1e80 if a else 0x163c),self.perf)
        self.memory,self.plan,self.pll,self.out=[self.mem+i for i in (0x6000,0x7000,0x7400,0x7800)]
        self.clk,self.pmu=self.mem+0x8000,self.mem+0xe000
        self.put(self.g+(0x1e70 if a else 0x1634),self.clk)
        self.h(0x2f6040 if a else 0x6a4000,self.initial,4)
        self.put(self.memory+(0x630 if a else 0x31c),self.stub(self.solve,4))
        self.put(self.clk+(0x4c0 if a else 0x264),self.stub(self.command,3))
        self.orig=self.stub(self.native,3)
        self.put(self.clk+(0x4d0 if a else 0x26c),self.orig)
        if not a:self.stop_at([0x77b0ed,0x77b0d5])
    def initial(self,g,m,p,o):
        check((g,m,p,o)==(self.g,self.memory,self.plan,self.out),"initial memory plan")
        self.events.append("plan")
        self.d(o,0x5afad)
        return 0x51 if self.f==1 else 0
    def solve(self,g,m,p,o):
        check((g,m,p)==(self.g,self.memory,self.pll),"inner PLL")
        self.events.append(("solver",self.i(p+8)))
        self.d(o,self.value)
        return 0x42 if self.f==2 else 0
    def calculate(self,die,f,frac,parent,left,mid,right,delta,value):
        self.setlate(die)
        self.f=f
        self.value=value
        p=self.plan
        self.put(p+0x78,self.pll)
        self.d(p+8,parent)
        self.w(p+0x38,pack("<III",left,mid,right))
        self.byte(p+0x48,frac)
        self.d(p+0x4c,delta)
        self.d(self.pll+0x1c,0 if f==3 else 0x400)
        self.d(self.pll+8,0xaaaa)
        self.d(self.out,0x5555)
        rc=self.call(0x2e6f10 if self.wide else 0x697640,self.g,self.memory,p,self.out)
        return rc&U,self.i(self.out),self.i(self.pll+8),list(self.events)
    def rows(self,die,long,f):
        self.setlate(die)
        a=self.wide
        p=self.perf
        rows=p+(0x243b0 if a else 0x22a08)
        ids=[3,17,5,7,6,4,14,15,18] if long else [5,7,6,4,14,15]
        self.w(rows-8,bytes(0x200))
        self.d(rows-8,1 if f!=1 else 0)
        self.d(rows+0x1c8,len(ids)+int(f==2))
        self.d(rows+0x1cc,int(f==3))
        self.w(p+(0xae1 if a else 0x58d),bytes((int(f==4),int(f!=5))))
        self.put(self.g+(0x1e80 if a else 0x163c),p+int(f==6))
        for j,t in enumerate(ids):self.d(rows+j*24,t+int(f==7 and j==4))
        if f>=8:self.byte(rows+24*(len(ids)-1)+f-4,83)
        if a:
            self.frame(rsi=self.g,rbx=p,rbp=0)
            self.advance(0x3e6608,0x3e660e)
        else:
            self.frame(ebp=self.g,ebx=p)
            self.advance(0x76f03c,0x76f043)
        return self.r(rows-8,0x200)
    def command(self,g,c,p):
        check((g,c)==(self.g,self.clk),"transition")
        self.events.append(self.r(p,240))
        if self.wide:check(not any(self.r(p+240,8)),"host pointer")
        if self.f!=7:self.byte(p+2,1)
        return 0x49 if self.f==8 else 0
    def native(self,g,c,on):
        check((g,c)==(self.g,self.clk),"native command")
        self.events.append(("native",on&255))
        return 0x34
    def transition(self,die,site,f):
        self.setlate(die)
        a=self.wide
        self.f=f
        p,c,g=self.pmu,self.clk,self.g
        self.put(g+(0x1ef0 if a else 0x1674),p if f!=1 else 0)
        self.d(p+(0xa70 if a else 0x628),2 if f==2 else U if f==11 else 3)
        self.byte(p+(0x85c if a else 0x448),f!=3)
        self.byte(c+(0x4cbc if a else 0x335c),f!=4)
        self.byte(c+(0x4cd1 if a else 0x3369),255 if f==5 else 2)
        self.w(c+(0x4ed4 if a else 0x3478),pack("<BB6xI",32,int(f!=6),0x352f))
        self.put(g+(0x1e70 if a else 0x1634),c+int(f==9))
        on=2 if f==10 else site%2
        if a:
            sp=self.frame(rcx=g,rdx=c,rbx=c,rdi=c,r12=c,r8=on|0xffbbcc00)
            if site==1:
                self.put(sp+40,self.end)
                check(self.run(0x3e6a03)==self.end and self.rr(self.sp)==sp+48,"tail transition")
            else:
                start=0x3e68e6 if site==0 else 0x3f4b7c
                self.advance(start,start+6)
        else:
            sp=self.frame(esi=g,ebx=c,ebp=c,eax=self.orig,edx=self.orig,ecx=self.orig)
            self.w(sp,pack("<III",g,c,on))
            if site==0:self.advance(0x76f258,0x76f260,12)
            elif site==1:self.advance(0x76f31d,0x76f322,24)
            else:
                ip=self.run(0x77b0cf)
                check(ip==self.base+(0x77b0d5 if self.readreg("eax") else 0x77b0ed) and self.rr(self.sp)==sp+12,"event branch")
        return self.readreg("eax"),list(self.events)

def verify(x,p,moved,meta):
    pair=[Plan(pe,moved,meta) for pe in (x,p)]
    n=0
    def compare(which,*args):
        nonlocal n
        a,b=(getattr(c,which)(*args) for c in pair)
        check(a==b,(which,args,a,b))
        n+=1
        return b
    for die,f,frac in product((7,8),range(4),(0,1)):
        compare("calculate",die,f,frac,1670000,3,12,2,3150,855000)
    for die in (0,4,6):compare("calculate",die,3,1,800000,1,8,2,0,1234)
    rand=Random(391)
    for i in range(440):
        v=[rand.getrandbits(32 if i%2 else 10) for _ in range(6)]
        if i%5==0:v[i%6]=0
        compare("calculate",7,0,i%3!=0,*v)
    for case in product((0,6,7,8),(0,1),range(28)):
        out=compare("rows",*case)
        if case[0]>=7 and not case[2]:check(out[0x1d0]==(8 if case[1] else 5),"plan length")
    for case in product((0,6,7,8),range(4),range(12)):compare("transition",*case)
    return n
