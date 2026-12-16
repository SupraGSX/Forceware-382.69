"""Board requests at the stock XP entry, using synthetic live object groups."""
from itertools import product
from struct import pack
from perf391_cases import Tables,check,U

class Board(Tables):
    def __init__(self,pe,moved,meta):
        super().__init__(pe,moved,meta)
        a=self.wide
        self.u.mem_map(self.mem+0x90000,0xf0000)
        self.v=self.mem+0x90000
        self.clk=self.mem+0xa0000
        self.perf=self.mem+0xb0000
        self.obj=self.mem+0xe0000
        self.array=self.mem+0xe2000
        self.buf=self.mem+0xf0000
        self.put(self.g+(0x1e80 if a else 0x163c),self.perf)
        self.put(self.g+(0x1eb8 if a else 0x1658),self.v)
        self.put(self.g+(0x1e70 if a else 0x1634),self.clk)
        self.gpu_v=self.v
    def begin(self,die,unit,k,h,src_size,offset,size,read,fault,fw,error):
        self.init(die,fault,fw,error)
        a=self.wide
        self.put(self.slot,0 if fault==21 else self.pmu)
        self.d(self.busy,int(fault==22))
        self.put(self.slot+(16 if a else 8),self.g+int(fault==23))
        self.put(self.slot+(24 if a else 12),self.pmu)
        self.put(self.slot+(40 if a else 20),self.cpu)
        self.d(self.slot+(12 if a else 24),int(fault!=24))
        self.group=h
        self.req=h+((64 if read else 40) if a else (40 if read else 24))
        self.n=size
        self.source_size=src_size
        self.dst=self.cpu+offset
        self.w(h,bytes(0x70))
        self.w(self.dst-8,b"\xa3"*(size+16))
        self.w(self.buf-8,bytes(8+src_size)+b"\x78"*8)
        self.w(self.array,bytes(256*self.size))
        self.put(h+8,self.array)
        self.w(h+(32 if a else 20),bytes((unit,k)))
        self.byte(h+(24 if a else 16),32)
        self.d(self.req+4,src_size)
        self.put(self.req+8,self.buf)
        self.get=read
        self.later=None
    def configure(self,i,tag):
        obj=self.obj+i*0x300 if i<8 else self.obj+0x1800
        self.put(self.array+i*self.size,obj)
        self.byte(obj,tag)
        self.w(obj+(0x66 if self.wide else 0x3e),b"\xe6\xef")
        self.d(self.buf+4+4*(i//32),self.i(self.buf+4+4*(i//32))|(1<<(i%32)))
        self.byte(self.buf+2,i+1)
    def reply_rows(self):
        z=self.dst
        step=self.step_size
        head=48 if self.unit==28 else 16
        check(self.r(z,head)==self.r(self.buf,head) and not any(self.r(z+head,self.n-head)),"read initialization")
        for i in self.indices:
            row=z+head+step*i
            self.w(row,bytes((j+11*i)&255 for j in range(step)))
            tag=self.r(self.ptr(self.array+i*self.size),1)[0]
            self.byte(row,tag+int(self.unit==28))
            if i==self.indices[-1] and self.fault==26:self.byte(row,0xaa)
        if self.fault==27:self.byte(z+2,0)
        if self.fault==28:self.byte(z+4,0)
    def synchronous(self,g,p,c,r,d,q,cb,ctx,seq,t):
        if self.get:self.reply_rows()
        return super().synchronous(g,p,c,r,d,q,cb,ctx,seq,t)
    def execute(self):
        before=self.r(self.buf,self.source_size)
        if self.wide:rc=self.call(0x1803e0,self.g,self.group,self.req)
        else:
            self.reg(edi=self.g,ebx=self.group,eax=self.req)
            rc=self.call(0x568b90)
        if self.later:
            check(self.live and self.i(self.busy)==1,"board lease duration")
            cb,args=self.later
            self.call(cb-self.base,*args)
        check(not self.live and self.i(self.busy)==int(self.fault==22),"board cleanup")
        check(self.r(self.dst-8,8)==self.r(self.dst+self.n,8)==b"\xa3"*8,"surface boundary")
        check(self.r(self.buf+self.source_size,8)==b"\x78"*8,"host boundary")
        after=self.r(self.buf,self.source_size)
        if (rc and self.fault not in (13,14)) or not self.get:check(before==after,("caller mutation",self.wide,self.fault,rc,self.get))
        return rc&U,list(self.events),after,self.r(self.dst,self.n)
    def trial(self,die,unit,k,read,fault,fw=0,error=0):
        self.unit=unit
        a=self.wide
        if unit==14:
            h=self.v+((0x5a0,0x7b8,0x9d8) if a else (0x2e0,0x3fc,0x51c))[k]
            size=n=0x610 if read or k==1 else 0x410
            off=(0x59108 if k==0 else 0x58af8) if read else (0x586e8,0x57cc8,0x582d8)[k]
        elif unit==28:
            h=self.clk+(0x3790 if a else 0x272c)
            size=n=0x1020
            off=0x12c78
        else:
            h=self.perf+(0x6180 if a else 0x5a98)
            size,n,off=0x410,0x210,0x50868
        self.begin(die,unit,k,h,n,off,size,read,fault,fw,error)
        self.indices=(0,3,254 if unit==28 else 31)
        head=48 if unit==28 else 16
        self.byte(self.buf,2 if unit==28 else 1)
        self.step_size=48 if unit==14 else 16 if unit==28 else 32
        self.byte(h+(24 if a else 16),255 if unit==28 else 32)
        if read:
            self.w(self.req,bytes((4 if unit==19 else 2,0,head,48 if unit==14 else 16)))
            self.w(self.buf+head,b"\x2c"*(n-head))
        for j,i in enumerate(self.indices):
            self.configure(i,(3 if k==1 else 1) if unit==14 else j%2 if unit==28 else (2,7,9)[j])
            if not read:
                row=self.buf+16+(48 if k==1 else 32)*i
                self.w(row,bytes(range(28)))
                self.byte(row,3 if k==1 else 1)
        self.d(h,self.i(self.buf+4))
        if fault==15:self.d(self.req+4,n-1)
        if fault==16:self.byte(self.buf,4)
        if fault==17:self.d(h,3)
        if fault==18:self.byte(self.buf+16,9)
        if fault==19:self.byte(self.buf+44,9)
        if fault==20:self.put(self.req+8,0)
        if fault==25:self.put(self.array+3*self.size,0)
        return self.execute()

def compare(case,a,b):
    if a!=b:
        i=next(i for i in range(len(a)) if a[i]!=b[i])
        if i>=2:
            pos=next(j for j in range(len(a[i])) if a[i][j]!=b[i][j])
            raise ValueError((case,i,hex(pos),a[i][pos:pos+8],b[i][pos:pos+8]))
        raise ValueError((case,i,a[i],b[i]))
def verify(x,p,moved,meta):
    pair=[Board(pe,moved,meta) for pe in (x,p)]
    n=0
    for die,selection,fault in product((7,8),((14,0,0),(14,1,0),(14,2,0),(14,0,1),(14,2,1),(28,4,1),(19,0,1)),range(29)):
        case=(die,*selection,fault,0,0x31 if fault==13 else 0)
        compare(case,*(c.trial(*case) for c in pair))
        n+=1
    for unit,k in ((14,0),(14,2),(28,4),(19,0)):
        for fw in (0,1,0x7f,0xff):
            case=(7,unit,k,1,0,fw)
            compare(case,*(c.trial(*case) for c in pair))
            n+=1
    return n
