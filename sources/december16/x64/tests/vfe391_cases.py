"""Equation graphs, including linked branches, sparse indices and cycles."""
from board391_cases import Board,compare,check,U
from itertools import product
from struct import pack

class Vfe(Board):
    def __init__(self,pe,moved,meta):
        super().__init__(pe,moved,meta)
        self.scratch=self.mem+0x110000
        self.scratch_live=False
        self.h(0x4d0250 if self.wide else 0x82f730,self.dependencies,3)
    def alloc(self,k,n,t):
        if (t&U)!=0x37455646:return super().alloc(k,n,t)
        check(self.live and not self.scratch_live and n==0x3000 and not (k&U),"scratch alloc")
        self.events.append("scratch")
        if self.fault==26:return 0
        self.scratch_live=True
        self.w(self.scratch-16,b"\x9c"*0x3020)
        return self.scratch
    def free(self,p):
        if p!=self.scratch:
            check(not self.scratch_live,"free in reverse order")
            return super().free(p)
        check(self.scratch_live and self.live and self.r(p-16,16)==self.r(p+0x3000,16)==b"\x9c"*16,"equation bounds")
        self.scratch_live=False
        self.events.append("scratch freed")
    def equations(self,d):
        f=self.fault
        self.byte(d,3 if f==30 else 2)
        for i,kind,var,link,l,r in ((0,1,3,255,7,254),(7,2,31,63,245,254),(63,3,5,255,0,0),
                                     (245,3,1,255,0,0),(254,3,2,255,0,0)):
            self.byte(d+4+i//8,self.r(d+4+i//8,1)[0]|(1<<(i%8)))
            a=d+48+32*i
            self.w(a,bytes((kind,var,link,4))+bytes(range(4,28)))
            self.w(a+13,bytes((l,r)))
        if f==31:self.byte(d+35,128)
        if f==32:self.byte(d+48,0)
        if f==33:self.byte(d+48+28,1)
        if f==34:self.byte(d+48+1,32)
        if f==35:self.byte(d+48+13,10)
        if f==36:self.byte(d+48+13,0)
        if f==37:self.byte(d+48+63*32+2,7)
        if f==38:self.byte(d+48+1,21)
        if f==39:self.byte(d+48+7*32+13,0)
        if f==40:self.byte(d+48+7*32+2,1)
        if f==41:self.byte(d+48+13,255)
    def dependencies(self,g,h,d):
        check((g,h,d)==(self.g,self.eq,self.scratch) and self.scratch_live,"equation arguments")
        check(self.r(d,0x3000)==bytes(0x3000) and self.i(self.busy)==1,"initial workspace")
        self.events.append("equation serialization")
        self.equations(d)
        return 0x45 if self.fault==27 else 0
    def trial(self,die,k,f,fw=0):
        a=self.wide
        parent=self.perf+(0x6180 if a else 0x5a98)
        self.eq=parent+(0x220 if a else 0x120)
        h=self.eq if k else parent
        self.unit=19
        self.begin(die,19,k,h,0x2010 if k else 0xc10,0x174a8 if k else 0x194b8,0x2010 if k else 0x1210,0,f,fw,0x31 if f==13 else 0)
        if k:self.equations(self.buf)
        else:
            self.w(self.eq+(32 if a else 20),bytes((19,1)))
            self.d(self.eq+(44 if a else 28),0x2010)
            self.byte(self.buf,1)
            for i,kind in ((1,7),(2,8),(3,2),(5,9),(31,3)):
                self.configure(i,kind)
                row=self.buf+16+96*i
                self.w(row,bytes((kind,))+bytes(range(1,96)))
                if i==3:self.w(row+12,bytes((31,5)))
                if i==31:self.w(row+12,bytes((1,2)))
            if f==16:self.byte(self.buf,2)
            if f==17:self.byte(self.buf+16+96,6)
            if f==18:self.byte(self.buf+16+96*3+12,32)
            if f==19:self.byte(self.buf+16+96*3+12,22)
            if f==25:self.byte(self.eq+(33 if a else 21),2)
            if f==28:self.d(self.eq+(44 if a else 28),0x2011)
            if f==29:self.byte(self.buf+16+96*31+12,3)
        if f==15:self.d(self.req+4,6)
        if f==20:self.put(self.req+8,0)
        result=self.execute()
        check(not self.scratch_live,"scratch leak")
        return result

def verify(x,p,moved,meta):
    pair=[Vfe(pe,moved,meta) for pe in (x,p)]
    n=0
    for case in product((7,8),(0,1),range(42)):
        a,b=(c.trial(*case) for c in pair)
        compare(case,a,b)
        if not case[2]:check(a[0]==0,("valid VFE",case,a[:2]))
        if case[1]==0 and case[2] in (29,34,35,36,37,38,39,40):check(a[0]==31,("invalid graph",case,a[:2]))
        n+=1
    return n
