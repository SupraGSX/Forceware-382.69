"""Use each original legacy EDID dispatch around a recorded copy."""
from itertools import product
from struct import pack
from falcon import Machine,U,check

class Readback(Machine):
    def __init__(self,p,moved,meta):
        super().__init__(p,moved,int(meta["dpu"]["provider"],16))
        self.buf=self.mem+0x7000
        a=self.wide
        self.ok,self.abort=(0x19e4b0,0x19f148) if a else (0x582d97,0x5837d7)
        self.stop_at((self.ok,self.abort))
        self.h(0x387f0 if a else 0x4549c0,self.dispatch,7 if a else 8)
    def dispatch(self,*args):
        check(args==self.args,("copy arguments",args,self.args))
        self.events.append(args[5 if self.wide else 6])
        if self.wide:self.d(self.rr(self.sp)+0x30,0xa55a)
        return self.error
    def execute(self,fmt,extensions,length,error):
        self.events.clear()
        self.error=error
        a=self.wide
        self.w(self.buf,bytes(range(256)))
        self.byte(self.buf+126,extensions)
        before=self.r(self.buf,256)
        if a:
            self.args=0x87,0,0,self.buf,0x987654321,length,1
            sp=self.frame(rcx=0x87,rdx=0,r8=0,r9=self.buf,rdi=self.buf,r12=0x87)
            self.w(sp+32,pack("<3Q",*self.args[4:]))
            self.d(sp+0xf8,0x87)
            self.d(sp+0x40,fmt)
            result=sp+0xf0
            start=0x19e455
        else:
            self.args=0x87,0,0,self.buf,0x87654321,9,length,1
            sp=self.frame(ebx=self.buf)
            self.w(sp,pack("<8I",*self.args))
            self.d(sp+0x20+0x14,fmt)
            result=sp+0x20+0x7c
            start=0x582d50
        self.d(result,0xbeef)
        end=self.run(start)-self.base
        check(end==(self.abort if error else self.ok),"copy status")
        check(self.rr(self.sp)==sp+(0 if a else 32) and self.r(self.buf,256)==before,"copy stack or payload")
        check(self.events==[length],"one dispatch")
        if a:check(self.readreg("r12")==0x87,"preserve request")
        if error:check(self.rr(self.ax)&U==error,"legacy copy status")
        return self.i(result)

def verify(old,new,moved,meta):
    tests=[Readback(p,moved,meta) for p in (old,new)]
    n=0
    for c in product((0xf,0x10,0x11,0x12,0x13,0x14,0x15,0x20,0x21),(0,1,2,4,255),
                     (0,1,126,127,128,192,255,256),(0,0x31)):
        x,y=[t.execute(*c) for t in tests]
        check(x==y,(c,x,y))
        if not c[3] and c[0] in (0x13,0x14) and c[1] and c[2]==256:check(y==256,"two blocks")
        if y!=0xbeef:check(y<=c[2],"advertised beyond copy")
        n+=1
    return dict(copies=n,**blocks(old,new,moved,meta))
class LegacyBlockRead(Readback):
    """Exercise the size cap in the original caller and record the bytes copied."""
    def __init__(self,p,moved,meta):
        super().__init__(p,moved,meta)
        self.cookie=self.mem+0xa000
        self.out=self.mem+0xc000
        self.put(self.g+(0x4e8 if self.wide else 0x274),self.stub(self.size,1))
    def size(self,context):
        check(context==self.g,"legacy monitor context")
        self.reads+=1
        return self.size_in
    def dispatch(self,*args):
        result=super().dispatch(*args)
        if not result:
            self.copy(self.out,self.buf,self.args[-2])
        return result
    def blocks(self,raw,error=0):
        self.events.clear()
        self.error=error
        self.size_in=len(raw)
        self.reads=0
        n=min(self.size_in,256)
        fmt=raw[18]*16+raw[19]
        self.w(self.buf,raw)
        self.w(self.out-8,b'\xad'*400)
        self.q(self.cookie,self.out)
        if self.wide:
            self.args=0x87,0,0,self.buf,self.out,n,1
            sp=self.frame(rbx=self.g,rbp=self.cookie,rdi=self.buf,r15=1,r12=0x77)
            self.w(sp+32,bytes(24))
            self.d(sp+0xf8,0x87)
            self.d(sp+0x40,fmt)
            result=sp+0xf0
            start=0x19e402
        else:
            self.args=0x87,0,0,self.buf,self.out,0,n,1
            sp=self.frame(edi=self.g,ebx=self.buf,esi=self.cookie,ebp=0)
            self.d(sp+0x80,1)
            self.d(sp+0x78,0x87)
            self.d(sp+0x14,fmt)
            result=sp+0x7c
            start=0x582d08
        self.d(result,0xbeef)
        end=self.run(start)-self.base
        check(end==(self.abort if error else self.ok) and self.rr(self.sp)==sp,"legacy return")
        check(self.reads==(2 if self.size_in>256 else 3) and self.events==[n],"native cap")
        check(self.r(self.buf,len(raw))==raw,"EDID modified")
        wrote=0 if error else n
        check(self.r(self.out-8,400)==b'\xad'*8+raw[:wrote]+b'\xad'*(392-wrote),"legacy overflow")
        return self.i(result)

def blocks(old,new,moved,meta):
    from edid import vectors
    tests=[LegacyBlockRead(p,moved,meta) for p in (old,new)]
    samples=vectors()
    for k,raw in samples.items():
        for error in (0,0x31):
            x,y=(t.blocks(raw,error) for t in tests)
            check(x==y and x==(0xbeef if error else min(len(raw),256)),(k,error,x,y))
    return dict(records=len(samples),cases=2*len(samples),two_extensions_copied_and_reported=256)
