"""Display and miniport handshake tests. The AUX sink and physical training are simulated."""
from struct import pack,unpack
from itertools import product
import unicorn as uc
from unicorn import x86_const as r
from fixtures import CPU
from images import check
from link_cases import PAIRS,fits
M=0x44505031
MASK=0x400

class Local(CPU):
    def hook(self,rva,func,n):
        def invoke(u,addr,size,unused):
            sp=self.rr(self.sp)
            check(sp%16==8,("misaligned native call",hex(rva)))
            ret=self.ptr(sp)
            args=[self.rr(i) for i in self.regs[:n]]+[self.ptr(sp+40+8*i) for i in range(max(0,n-4))]
            result=func(*args)
            self.rw(self.sp,sp+8)
            self.rw(self.ax,result or 0)
            self.rw(self.ip,ret)
        a=self.base+rva
        self.u.hook_add(uc.UC_HOOK_CODE,invoke,begin=a,end=a)
    def import_call(self,iat,slot,f,n):
        pos=self.mem+0x15000+slot*16
        self.w(pos,b"\xcc")
        self.w(self.base+iat,pack("<Q",pos))
        self.hook(pos-self.base,f,n)
    def d(self,addr,x):self.w(addr,pack("<I",x&0xffffffff))
    def q(self,addr,x):self.w(addr,pack("<Q",x))
    def frame(self,**kw):
        a=self.top-0x1000+8
        self.w(a,b"\x68"*0x900)
        self.rw(self.sp,a)
        for k,v in kw.items():
            self.rw(getattr(r,"UC_X86_REG_"+k.upper()),v)
        return a
    def step(self,begin,end):
        sp=self.rr(self.sp)
        ip=self.run(begin,end)
        check(ip==self.base+end and sp==self.rr(self.sp),("wrong rejoin",hex(begin),hex(ip-self.base),hex(end)))
    def leave_stub(self,ptr,zero,n):
        check(zero==0 and n==44,"clear extent")
        self.w(ptr,bytes(n))
        return ptr

class Port(Local):
    def __init__(self,p,moved):
        super().__init__(p,moved)
        self.record=self.mem+0x3000
        self.pkt=self.mem+0x7000
        self.allowed=255
        self.bpc=10
        self.calls=[]
        self.hook(0x38340,self.leave_stub,3)
        self.hook(0x10c60,self.lookup,2)
        self.hook(0x12070,self.train,7)
        self.hook(0x50c310,self.color,3)
        self.hook(0x13090,lambda rec:6,1)
        self.hook(0x11bd0,self.read_caps,7)
        self.d(self.mem+0x15b0,0x99661234)
        self.d(self.record,MASK)
        self.d(self.record+0x2cf8,2)
        self.d(self.record+0x2cfc,8)
        self.d(self.record+0x2d2c,0x14)
        self.w(self.record+0x2d30,pack("<II",30,4))
    def read_caps(self,device,mask,pointer,size,offset,length,rw):
        check((device,mask,size,offset&0xffffffff,length&0xffffffff,rw&0xffffffff)==(self.mem,MASK,16,0x2200,15,1),"extended AUX request")
        self.w(pointer,self.sink)
        self.calls.append((offset&0xffffffff,length&0xffffffff))
        return self.err
    def lookup(self,device,mask):
        check(device==self.mem and mask==MASK,"training owner")
        return self.record
    def color(self,ptr,length,out):
        check(ptr==self.record+0x30,"EDID pointer")
        self.w(out,bytes([self.bpc]))
    def train(self,device,mask,handle,lanes,rate,opt,flags):
        rate&=0xffffffff
        check((device,mask,handle,opt&0xffffffff,flags&0xffffffff)==(self.mem,MASK,0x99661234,1,0),"native training arguments")
        self.calls.append((rate,lanes))
        if not (self.allowed>>PAIRS.index((rate,lanes)))&1:return 6
        self.d(self.record+0x2d8c,rate)
        self.d(self.record+0x2d90,lanes)
        return 0
    def policy(self,arch,impl):
        f=self.frame(rbx=self.mem,rax=self.mem+0x1064)
        self.d(self.mem+0xcf8,arch)
        self.d(self.mem+0xcfc,impl)
        self.step(0x187a9,0x187b4)
        check(self.rr(self.ax)==self.mem+0x1064,"registry value pointer")
        val=self.i(f+0x4f8)
        check(val==(0x65432187 if (arch,impl)==(0x130,7) else 0x65432178),"default order")
        self.d(self.mem+0x1064,val)
    def query(self,marker,history=0,dp=True):
        self.calls=[]
        ptr=self.pkt
        self.d(self.record+0x2d00,history)
        self.d(self.record+0x2cfc,8 if dp else 1)
        self.w(ptr-8,b"\x55"*68)
        self.w(ptr,pack("<I",0x12)+b"\x77"*40+pack("<II",marker,MASK))
        self.frame(rbx=ptr,r9=ptr,rsi=self.mem,rbp=1,rdi=0,r14=ptr+0x100)
        if dp:
            self.step(0x1cc22,0x1ccb9)
            check(self.rr(r.UC_X86_REG_RCX)==self.record,"post-query native context")
            self.step(0x1cf0d,0x1cf42)
        else:
            self.step(0x1cc22,0x1cf42)
        check(self.i(ptr+0x2c)==0 and self.i(ptr+0x30)==MASK and self.i(ptr)==0x12,"marker or mask")
        check(self.r(ptr-8,8)+self.r(ptr+52,8)==b"\x55"*16 and self.r(ptr,52)==self.r(ptr+0x100,52),"packet copy")
        return self.i(ptr+12),self.i(ptr+16)

def test_training(c):
    count=0
    for a,i in product([0xc0,0x120,0x130,0x140],(2,4,6,7,8)):
        c.policy(a,i)
    for die,bpc,rate,lanes,bits in product((2,7),(6,8,10,12),(6,10,20,30),(1,2,4),(0,0x01,0x22,0x40,0x80,0x5f,0xff)):
        c.policy(0x130,die)
        c.allowed=bits
        c.bpc=bpc
        c.w(c.record+0x2d30,pack("<II",rate,lanes))
        c.d(c.record+0x18,500000)
        selected=c.query(M)
        tries=([6,7] if die==7 else [7,6])+[5,4,3,2,1,0]
        permitted=[n for n in tries if PAIRS[n][0]<=rate and PAIRS[n][1]<=lanes]
        check(c.calls==[PAIRS[n] for n in permitted],("probe order",die,c.calls,permitted))
        good=[n for n in permitted if bits>>n&1]
        check(c.i(c.record+0x2d00)==sum(1<<j for j in good),"training history")
        expected=max((PAIRS[n] for n in good),key=lambda pair:pair[0]*pair[1],default=(0,0))
        check(selected==expected,("trained pair",selected,expected))
        cap=selected[0]*selected[1]*21600//(3*min(8,bpc))
        check(c.i(c.record+0x18)==cap,"trained ceiling")
        count+=1
    c.d(c.record+0x2d30,30)
    c.d(c.record+0x2d34,4)
    for marker in (0,M,M-1,M+1):
        check(c.query(marker,0,False)==(0,0) and not c.calls,"non-DP query")
        check(c.query(marker,0x40)==(20,4) and not c.calls,"second training")
        if marker!=M:
            check(c.query(marker)==(30,4) and not c.calls,"passive capabilities")
    for rate in range(33):
        c.frame(rbx=c.pkt,rbp=1,rdi=0)
        c.d(c.pkt+12,rate)
        c.step(0x1e72c,0x1e741)
        check(c.rr(r.UC_X86_REG_R12)==int(rate in (6,10,20,30)),"full training gate")
    for bpc in range(256):
        c.frame(rdi=c.record,rcx=3*bpc)
        c.step(0x29e71,0x29e95)
        check(c.i(c.record+24)==30*4*21600//(3*(min(8,bpc) or 8)),"recalculated ceiling")
    return dict(positive_and_negative_training=count,default_orders=20,full_training_gate=33,depths=256)

def test_caps(c):
    n=0
    buf=c.mem+0xb000
    dest=c.mem+0xc000
    for marked,err,ver,rate,lanes in product([0,128],[0,0x56],[16,18,20],[6,10,20,30,11,0],[1,2,4,8]):
        data=bytearray(0x90)
        data[:4]=bytes((18,10,4,0))
        data[14]=marked
        data[15]=71
        c.sink=bytes([ver,rate,lanes|128,1])+bytes(range(4,15))
        c.err=err
        c.calls=[]
        c.w(buf,bytes(data))
        c.w(dest-8,b"\xa7"*68)
        c.frame(rdi=c.mem,r12=MASK,rbp=buf,rbx=dest-0x2d2c,rax=0)
        c.step(0x12bba,0x12bd9)
        check(len(c.calls)==bool(marked),"unexpected transaction")
        if marked and not err and ver>=18 and rate in (6,10,20,30) and lanes in (1,2,4):
            data[:15]=c.sink
        check(c.r(buf,len(data))==bytes(data),"receiver precedence")
        check(c.r(dest-8,8)+c.r(dest+52,8)==b"\xa7"*16,"receiver parse bounds")
        actual=c.r(dest,52)
        c.w(dest-8,b"\xa7"*68)
        c.call(0x4d0,buf,0x90,dest,52)
        check(c.r(dest,52)==actual,"original parse")
        n+=1
    return n

def mini(p,moved):
    c=Port(p,moved)
    result=test_training(c)
    result["aux"]=test_caps(c)
    return result

class Mode(Local):
    def __init__(self,p,moved,mp):
        super().__init__(p,moved)
        self.port=mp
        self.port.policy(0x130,2)
        self.packet=self.mem+0x4000
        self.array=self.mem+0x5000
        self.maskptr=self.array+0x200
        self.d(self.maskptr,MASK)
        self.q(self.mem+8,self.mem+0xb000)
        self.import_call(0x85b490,0,self.io,7)
        self.import_call(0x85b4a0,1,self.release,1)
        self.hook(0x4f330,self.configure,10)
        self.hook(0x4dcf0,self.is_dp,2)
        self.stop_at([0x50a1b,0x5223f,0x50af6,0x5160f,0x52337,0x52897])
        self.history=0
        self.events=[]
        self.dp=True
        self.allow_retry=False
        self.fail=0
    def release(self,ptr):
        check(ptr==self.array,"free owner")
        self.events.append("release")
    def is_dp(self,pdev,mask):
        check((pdev,mask)==(self.mem,MASK),"cleanup query")
        self.events.append('is_dp')
        return int(self.dp)
    def io(self,handle,code,req,size,pkt,n,out):
        check(handle==self.mem+0xb000 and code==0x232ee0 and size==16 and (n&0xffffffff)==52,"IOCTL framing")
        check(self.r(req,16)==pack("<IIQ",0x782e,52,pkt),"query pointer")
        check(self.r(pkt,52)==pack("<13I",0x12,*([0]*10),M,MASK),"query request")
        self.events.append("query")
        if self.fail==self.events.count("query"):return 0x57
        self.port.query(M,self.history)
        self.w(pkt,self.port.r(self.port.pkt,52))
        self.d(out,52)
    def configure(self,device,mask,*args):
        check((device,mask)==(self.mem,MASK),"configuration owner")
        check([a&0xffffffff for a in args]==[0,0]+[0xffffffff]*4+[0,0],"configuration defaults")
        self.events.append("configure")
        if self.allow_retry:self.port.allowed=0x40
        return 1
    def start(self,site,history,allowed,retry,error=0,mask=MASK):
        self.history=history
        self.port.allowed=allowed
        self.allow_retry=retry
        self.fail=error
        self.events=[]
        self.frame(rcx=self.mem,rdx=mask,r8=self.packet)
        self.w(self.packet-8,b"\x5c"*68)
        self.step(site,site+5)
        check(self.r(self.packet-8,8)+self.r(self.packet+52,8)==b"\x5c"*16,"preparation bound")
        rate,lanes=unpack("<II",self.r(self.packet+12,8))
        return self.rr(self.ax),list(self.events),(rate,lanes)
    def primary(self,clock,rate,lanes,depth):
        f=self.frame(rbx=self.mem,rsi=self.array,rdi=depth,r8=rate,r13=self.maskptr,r15=0)
        self.q(f+0x58,self.array if clock is not None else 0)
        self.d(self.array,clock or 0)
        self.d(f+0x1bc,rate)
        self.d(f+0x1c0,lanes)
        self.d(f+0x658,0)
        choice=0
        if fits(clock,rate,lanes,depth):choice=depth or 2
        elif 3<=depth<=5 and fits(clock,rate,lanes,2):choice=2
        ok=self.base+0x50af6
        bad=self.base+0x5160f
        ip=self.run(0x50a50)
        check(ip==(ok if choice else bad) and self.rr(self.sp)==f,("mode decision",clock,rate,lanes,depth,hex(ip-self.base)))
        if choice:
            check([self.rr(rr) for rr in self.regs]==[self.mem,MASK,lanes,rate],"configuration link pair")
            check(self.i(f+0x38)==choice and self.rr(r.UC_X86_REG_RDI)==choice,"chosen depth")
        else:check(self.rr(r.UC_X86_REG_RSI)==self.array,"invalid cleanup pointer")
        return choice
    def alternate(self,clock,rate,lanes,depth,saved=True,is_dp=True):
        self.dp=is_dp
        self.events=[]
        f=self.frame(rbx=self.mem,rsi=2,rdi=2,r15=0,r12=self.array if saved else 0)
        self.q(f+0x630,self.mem+0x630)
        self.d(self.mem+0x8ac+8,MASK)
        for off,x in ((0x68,clock),(0x1a4,rate),(0x1a8,lanes),(0x1c0,depth),(0x8c,MASK)):self.d(f+off,x)
        ok=fits(clock,rate,lanes,depth)
        ip=self.run(0x522a7)
        check(ip==self.base+(0x52337 if ok else 0x52897) and self.rr(self.sp)==f,"alternate exit")
        if ok:
            check([self.rr(rr) for rr in self.regs]==[self.mem,MASK,lanes,rate] and not self.events,"alternate pair")
        else:
            check(self.rr(r.UC_X86_REG_RBP)==self.mem+0x630 and self.events==["is_dp"]+(["release"] if saved and is_dp else []),"alternate cleanup")
        return ok

def handshake(mini,disp,moved):
    c=Mode(disp,moved,Port(mini,moved))
    q=["query"]
    retry=["query","configure","query"]
    for site in [0x50a16,0x5223a]:
        check(c.start(site,0,255,0)==(0,q,(30,4)),"primary training")
        check(c.start(site,0,0x40,0)==(0,q,(20,4)),"lower training")
        check(c.start(site,2,0,0)==(0,q,(10,1)),"reuse history")
        check(c.start(site,0,0,1)==(0,retry,(20,4)),"retry")
        check(c.start(site,0,0,0)==(0,retry,(0,0)),"failed attempts")
        check(c.start(site,0,0,1,1)[:2]==(1,q),"first failure")
        check(c.start(site,0,0,1,2)[:2]==(1,retry),"second failure")
        for mask in [0,1,0x101,0x300,0x80000800]:
            check(c.start(site,0,0,1,mask=mask)[:2]==(1,[]),"invalid prep")
    for rate in range(33):
        f=c.frame(rsi=rate)
        c.d(f+0x54,0x36)
        c.step(0x4f460,0x4f46f)
        check(c.rr(r.UC_X86_REG_RSI)==(rate if rate in (6,10,20,30) else 0x36),"rate acceptance")
    count=0
    for rate,lanes,clock,depth in product((6,10,20,30,0,11),(1,2,4,3),(0,1,14850,24150,31975,54350,59400,108000,0xffffffff),range(7)):
        c.primary(clock,rate,lanes,depth)
        c.alternate(clock,rate,lanes,depth)
        count+=1
    c.primary(None,30,4,2)
    for saved,dp in product([False,True],repeat=2):
        c.alternate(108000,6,1,2,saved,dp)
    f=c.frame(rsi=0x80000000,rax=0)
    c.q(f+0x58,c.array)
    c.step(0x50ab5,0x5160f)
    check(c.rr(r.UC_X86_REG_RSI)==c.array,"primary cleanup restoration")
    return dict(marked_queries=24,primary_modes=count+1,alternate_modes=count+4,rate_gate=33,explicit_failed_selection=1)

def maintenance(display,moved):
    c=Local(display,moved)
    c.stop_at([0xcc01,0x218e8,0x21a2b,0x219ac])
    for lanes in range(256):
        a=c.frame(rbx=c.mem,rdi=0,rsi=MASK,r13=lanes)
        c.step(0xcbcc,0xcc01)
        check([c.rr(r) for r in c.regs]==[c.mem,MASK,0xffffffff,0xffffffff],"wake arguments")
        check([c.i(a+32+8*i) for i in range(6)]==[0xffffffff]*4+[0,0],"saved lane request")
    count=0
    packet=c.mem+0x5000
    port=c.mem+0x3000
    for kind,n,valid in product((0,1,2,3,6,0xffffffff),(0,1,127,128,255,256,257,0xffffffff),(False,True)):
        f=c.frame(rbx=packet,rdi=port,rsi=c.mem)
        c.d(f+0x9c,kind)
        c.d(packet+0x34,MASK)
        c.d(packet+0x38,n)
        c.d(port+4,0x12345678)
        c.d(port+8,0x123456 if valid else 0)
        c.q(c.mem+8,c.mem+0xb000)
        dest=0x218e8 if kind in (3,6) else 0x219ac if valid else 0x21a2b
        c.step(0x218d2,dest)
        if dest==0x219ac:
            check([c.rr(reg) for reg in c.regs]==[c.mem+0xb000,0x80362000,f+0xd0,8],"SetEDID transport")
            check(c.ptr(f+0xd0)==f+0x68 and c.ptr(f+0x78)==f+0x50 and c.i(f+0x70)==0x730242 and c.i(f+0x80)==24,"SetEDID header")
            check(c.i(f+0x50)==0x56 and c.i(f+0x54)==MASK and c.ptr(f+0x58)==(packet+64 if n else 0) and c.i(f+0x60)==min(256,n),"SetEDID validation")
        count+=1
    return dict(wake=256,setedid=count)
