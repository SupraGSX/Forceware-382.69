"""Invoke the real board request entry, compare every byte and each RPC event."""
from board391_cases import Board,compare,check,U
from itertools import product
from struct import pack

# Host size, PMU offset, PMU size, XP header length and stride.
GROUPS=(
 (0x830,0x79c8,0xa40,48,64),(0x4fe0,0x9038,0x5fd0,48,80),
 (0x210,0x75b8,0x410,16,16),(0x420,0x8c18,0x420,32,32),
 (0x1020,0xf008,0x1020,48,16),(0x610,0x8408,0x810,16,48),
 (0xcf60,0x1b308,0x10f30,48,208))
DOMAINS=(0x10,0x40,0x10000,0x40000,0x80000,0x100000,0x800000,0x1000000,0x2000000)
ORDINALS=(5,7,17,19,20,21,24,25,31)
class Clocks(Board):
    def __init__(self,pe,moved,meta):
        super().__init__(pe,moved,meta)
        a=self.wide
        self.b=self.mem+0x110000
        self.rom=self.mem+0x120000
        self.ctx=self.mem+0x130000
        self.put(self.g+(0x1ea8 if a else 0x1650),self.b)
        self.put(self.g+(0x3b8 if a else 0x1dc),self.stub(self.osc,4))
        self.put(self.clk+(0x4cb0 if a else 0x3354),self.ctx)
    def osc(self,g,a,b,r):
        check(g==self.g and not (a&U or b&U),"oscillator arguments")
        self.events.append(("read",r&U))
        return {31:0xbadf1100,32:U}.get(self.fault,2 if r&0x400 else 6)
    def trial(self,die,k,fault,variant=0,fw=0):
        a=self.wide
        n,off,size,head,step=GROUPS[k]
        h=(self.clk+(0x27c0 if a else 0x1ee0),self.clk+(0x2e60 if a else 0x2274),
           self.ctx,self.ctx+(0x438 if a else 0x23c),self.clk+(0x3790 if a else 0x272c),
           self.clk+(0x4cb8 if a else 0x3358),self.perf+(0x22008 if a else 0x20f50))[k]
        self.unit=19 if k==6 else 28
        self.begin(die,self.unit,2 if k==6 else k,h,n,off,size,False,fault,fw,0x31 if fault in (13,33) else 0)
        large=k in (1,4,6)
        self.byte(h+(24 if a else 16),255 if large else 32)
        self.byte(self.buf,2 if large else 1)
        self.w(self.req+2,bytes((head,step)))
        self.byte(self.clk+(0x29d9 if a else 0x1ffd),0x29)
        adj=0x100 if variant%2 else 0
        self.put(self.b+(0x840 if a else 0x440),self.rom)
        self.d(self.b+(0x848 if a else 0x444),0x204 if fault==26 else 0x9000)
        self.d(self.b+(0x1b7c if a else 0x1760),U if fault==27 else adj)
        self.d(self.b+(0x1b80 if a else 0x1764),0x100)
        self.d(self.b+((0x904 if a else 0x500)+(4 if k==3 else 0)),0x200)
        table=self.rom+0x200+adj
        self.w(table,bytes(0x8000))
        slaves,vf=(6,3) if not variant else (variant%7,variant%4)
        stride=13+3*slaves+2*vf
        count=(5,32,0,1)[variant%4]
        if k==0:
            self.d(self.buf+8,sum(1<<v for v in ORDINALS))
            self.w(self.buf+12,bytes(range(8))+b"\1\2")
        if k==1:
            self.w(h+(0x928 if a else 0x4b4),bytes((slaves,vf)))
            self.w(self.buf+36,bytes((slaves,vf)))
            self.w(table,bytes((16,8,13,255,3,slaves,2,vf)))
            self.d(self.ctx+(0x65c if a else 0x364),0 if fault==28 else 27000)
        if k==3:self.w(table,bytes((16,4,15,32)))
        if k==6:
            self.d(self.perf+(0x23260 if a else 0x218c0),count)
            self.d(self.buf+44,count)
            self.w(self.buf+36,bytes(range(8)))
        for j,i in enumerate((0,3,254 if large else 31)):
            tag=((2,4,5)[j],(0,2,3)[j],1,1,j%2,1,3)[k]
            self.configure(i,tag)
            obj=self.ptr(self.array+self.size*i)
            row=self.buf+head+i*step
            self.byte(row,tag)
            idx=(j+variant)%9
            domain=DOMAINS[idx]
            if k==0:
                self.d(row+4,ORDINALS[idx])
                self.d(row+8,domain)
                self.w(row+12,bytes(range(1,11)))
                if j:self.w(row+28,bytes(range(1,9)))
                if j:self.w(row+56,b"abcZ" if j==1 else b"X")
            if k==1:
                entry=table+8+i*stride
                typ=(j+variant)%3
                self.byte(entry,(2,0,1)[j]|(typ<<4))
                self.d(entry+5,0x45def)
                self.d(entry+9,0x10000 if fault==29 else 351)
                self.byte(obj+(0x40 if a else 0x24),typ)
                self.byte(row+1,typ)
                self.w(row+2,bytes(range(2,22)))
                self.w(row+44,bytes(range(1,25)))
            if k==2:
                self.w(row+1,bytes((j,1)))
                self.w(row+4,bytes(range(1,13)))
            if k==3:
                osc=(0,2,3,4,5,6,7,8,9)[idx]
                entry=table+4+i*15
                self.w(obj+(0x40 if a else 0x24),bytes((osc,j,26,8)))
                self.byte(entry,1)
                self.byte(entry+2,osc)
                self.byte(entry+7,j|32)
                self.w(entry+11,bytes((26,8)))
                self.byte(row+1,osc)
                self.w(row+2,bytes(range(2,28)))
                self.d(row+8,domain)
            if k==4:
                self.byte(row+1,87)
                if tag:self.w(row+4,pack("<IIi",1062500,1234,-30000 if variant else 30000))
                else:self.w(row+4,pack("<Ii",1650,-12000))
            if k==5:
                self.w(row+1,bytes((j,1)))
                self.d(row+4,domain)
                self.w(row+8,bytes(range(8,38)))
            if k==6:
                self.byte(row+1,j)
                self.w(row+4,bytes(range(1,5+count*6)))
        self.d(h,self.i(self.buf+4))
        if fault==15:self.d(self.req+4,n-1)
        if fault==16:self.byte(self.buf,4)
        if fault==17:self.d(h,3)
        if fault==18:self.byte(self.buf+head,9)
        if fault==19:self.byte(self.buf+head+step-1,9)
        if fault==20:self.put(self.req+8,0)
        if fault==25:self.put(self.array+3*self.size,0)
        if fault==30:self.byte(self.buf+35,128)
        if fault==34:self.byte(h+(24 if a else 16),0)
        if fault==35:self.byte(self.buf+head+3*step+2,0xaa)
        return self.execute()

def verify(x,p,moved,meta):
    pair=[Clocks(pe,moved,meta) for pe in (x,p)]
    n=0
    for die,k,fault in product((7,8),range(7),range(36)):
        case=(die,k,fault)
        a,b=(c.trial(*case) for c in pair)
        compare(case,a,b)
        if not fault:check(a[0]==0,("rejected valid clock table",case,a[:2]))
        if not fault and k==4:check(a[3][104:112]==pack("<II",0,30000),"typed VF delta")
        n+=1
    for k,v in product(range(7),range(1,10)):
        case=(7,k,0,v)
        a,b=(c.trial(*case) for c in pair)
        compare(case,a,b)
        check(a[0]==0,("valid clock variant",case,a[:2]))
        n+=1
    return n
