"""Compare the x86 and XP AMD64 command allocator, queue and callback sites."""
from struct import pack
from itertools import product
from falcon import Machine,U,check

UNITS={4:4,10:1,12:12,13:13,14:14,17:2,18:18,19:3,20:5,24:24}
def envelope(unit,wrong=0):
    return pack("<II",0x99031c00|unit,0x37410080|(UNITS.get(unit,0)<<8)) if not wrong else pack("<II",0x99031c00|unit,0x12345678)

class RPC(Machine):
    def __init__(self,pe,moved,meta):
        super().__init__(pe,moved,int(meta["dpu"]["provider"],16))
        a=self.wide
        self.pmu,self.f,self.c,self.dsc,self.rpc,self.timer,self.hdl,self.priv,self.heap,self.ack=[self.mem+k for k in (0x6000,0x8000,0x9000,0x9400,0x9600,0x9a00,0x9c00,0xa000,0xb000,0xd000)]
        self.put(self.g+(0x1ef0 if a else 0x1674),self.pmu)
        self.reserve=self.stub(self.bind,5)
        self.emit=self.stub(self.send,5)
        self.put(self.pmu+(0x388 if a else 0x1c8),self.reserve)
        self.put(self.f+(0x78 if a else 0x3c),self.emit)
        if a:
            self.h(0x37fd8,self.allocate,3)
            self.h(0x37fd2,self.free,1)
        else:
            self.put(self.base+0x88b8d8,self.stub(self.allocate,3))
            self.put(self.base+0x88b8d4,self.stub(self.free,1))
        self.done=self.stub(self.delivery,5)
        self.submit=self.stub(self.native,10)
        self.put(self.pmu+(0x340 if a else 0x1a4),self.submit)
        self.live=False
    def bind(self,g,p,ptr,h,t):
        check((g,p,ptr,h,t)==(self.g,self.pmu,self.c+8,self.hdl,self.timer),"DMEM bind")
        self.events.append(("bind",self.i(ptr)&65535))
        self.d(ptr+4,0x238)
        return self.error
    def send(self,g,f,q,c,t):
        check((g,f,q&U,c,t)==(self.g,self.f,1,self.c,self.timer),"enqueue arguments")
        self.events.append(("enqueue",self.r(c,28)))
        return self.error
    def alloc_case(self,die,unit,k,g,err,invalid=0):
        self.setlate(die);a=self.wide
        self.error=err
        cmd=envelope(unit,invalid==1)+pack("<I",16)+bytes(16)
        self.w(self.c,cmd)
        self.w(self.rpc,bytes((unit,0,int(invalid==2),255))+bytes(8)+bytes((k,g,0,0)))
        fm="<QIIII" if a else "<IIII"
        desc=pack(fm,self.rpc,4,16,int(invalid==3),*([0] if a else []))
        self.w(self.dsc,desc+desc)
        if a:
            sp=self.frame(rcx=self.g,rdx=self.pmu,r8=self.c+8,r9=self.hdl,rdi=self.dsc,rbx=self.pmu)
            self.put(sp+32,self.timer)
            self.step(0x39823c,0x398242)
            rc=self.rr(self.ax)&U
        else:
            sp=self.frame(edi=self.dsc,ecx=self.reserve)
            self.w(sp,pack("<5I",self.g,self.pmu,self.c+8,self.hdl,self.timer))
            self.advance(0x72d688,0x72d68e,20)
            rc=self.readreg("ebx")
        check(self.r(self.c,12)==cmd[:12] and self.i(self.c+12)==0x238,"restore logical length")
        return rc,list(self.events)
    def queue_case(self,die,unit,n,addr,wrong,err):
        self.setlate(die)
        self.error=err
        cmd=envelope(unit,wrong)+pack("<II",n,addr)+bytes(range(12))
        self.w(self.c,cmd)
        if self.wide:
            self.frame(rcx=self.g,rdx=self.f,r8=1,r9=self.c,r13=self.timer,rax=self.f)
            self.step(0x3984e1,0x3984ed)
            rc=self.readreg("ebp")
        else:
            sp=self.frame(eax=self.emit)
            self.w(sp,pack("<5I",self.g,self.f,1,self.c,self.timer))
            self.advance(0x72d8de,0x72d8e4,20)
            rc=self.readreg("ebp")
        check(not self.events or self.r(self.c+12,16)==cmd[12:],"allocation fields changed")
        return rc,list(self.events),self.r(self.c,12)
    def allocate(self,kind,n,tag):
        check((kind&U)==0 and 160<=n<=256 and not self.live,("pool",kind,n,self.live))
        self.events.append(("alloc",tag&U))
        if self.fail:return 0
        self.live=True;self.length=n
        self.w(self.heap,b"\x88"*(n+16))
        return self.heap
    def free(self,ptr):
        check(self.live and ptr==self.heap and self.r(self.heap+self.length,16)==b"\x88"*16,"pool release")
        self.live=False;self.events.append("free")
    def delivery(self,g,reply,arg,handle,status):
        check((g,arg,handle&U)==(self.g,self.priv,0x15745),"delivery identity")
        self.events.append(("reply",self.r(reply,12),status&U))
    def native(self,g,p,c,out,d,q,callback,ctx,seq,t):
        check((g,p,q&U,seq,t)==(self.g,self.pmu,1,self.hdl,self.timer),"submit identity")
        if c==self.c:
            self.events.append(("native",self.r(c,16),bool(out),bool(d),callback==self.done,ctx==self.priv))
        else:
            check(self.live and self.r(out,48)==b"\0\x30"+bytes(46),"copyback storage")
            n=24 if self.wide else 16
            check(self.r(d,n)==self.r(d+n,n),"shared DMEM")
            x=self.ptr(d)
            l=self.i(d+self.p.ptr+4)
            check(self.i(d+self.p.ptr)==4 and self.i(d+self.p.ptr+8)==0 and l in (16,20),"RPC descriptor")
            self.events.append(("submit",self.r(c,28),self.r(x,l)))
            self.pending=callback,ctx,x
        return self.error
    def acr(self,die,op,size,which,error=0,fault=0,fw=0):
        self.setlate(die)
        self.fail=fault==1
        self.error=error
        self.pending=None
        msg=pack("<4I",10|(size<<8),op,0x65432,0x900)
        self.w(self.c,msg)
        params=(self.g,self.pmu,self.c,self.ack if fault==2 else 0,self.dsc if fault==3 else 0,1,self.done,self.priv,self.hdl,self.timer)
        if self.wide:
            site=(0x31ebda,0x31ecf8,0x27add4)[which]
            sp=self.frame(rcx=self.g,rdx=self.pmu,r8=self.c,r9=params[3],rdi=self.pmu)
            self.w(sp+32,pack("<6Q",*params[4:]))
            self.step(site,site+6)
            rc=self.rr(self.ax)&U
        else:
            site=(0x6c5e85,0x6c5f77,0x63c1a4)[which]
            self.frame(esi=self.g,edi=self.pmu)
            self.step(site,site+6)
            native=self.readreg("ecx" if which==2 else "eax")
            rc=self.call(native-self.base,*params)
        check(self.r(self.c,16)==msg,"immutable ACR input")
        if self.pending and not rc:
            cb,ctx,r=self.pending
            check(self.live,"early free")
            self.byte(r+3,fw)
            if fault==4:self.byte(r,0)
            if fault==5:self.byte(r+1,12)
            if fault==6:self.byte(r+2,1)
            if fault==7:self.d(r+12,0xdead)
            self.w(self.ack,bytes((5 if fault==8 else 10,3 if fault==9 else 8,0,0)))
            self.call(cb-self.base,self.g,0 if fault==10 else self.ack,ctx,0x15745,0x46 if fault==11 else 0)
        check(not self.live,"unreleased context")
        return rc,list(self.events)
def verify(old,new,moved,meta):
    pair=[RPC(pe,moved,meta) for pe in (old,new)]
    count={}
    def compare(fn,*args):
        x,y=[getattr(t,fn)(*args) for t in pair]
        check(x==y,(fn,args,x,y))
        count[fn]=count.get(fn,0)+1
        return y
    for die,unit,k,get in product((2,7,8),(*UNITS,7),range(9),range(3)):
        compare("alloc_case",die,unit,k,get,k%2)
    for invalid,unit in product((1,2,3),UNITS):
        compare("alloc_case",7,unit,0,0,0x51,invalid)
    for die,unit,n,addr in product((2,7,8),(*UNITS,26),(0,12,16,20,24,36,48,156,160,164,208,404,65535),(0x100,0x103)):
        compare("queue_case",die,unit,n,addr,False,0x33 if n==16 else 0)
    for u in UNITS:compare("queue_case",7,u,16,0x4,True,0x13)
    for die,op,n,site in product((0,2,7,8),range(4),(8,12,16,20),range(3)):
        compare("acr",die,op,n,site)
    for k,err,fault in product(range(3),(0,0x34),range(12)):
        compare("acr",7,k,12 if k==2 else 16,k,err,fault)
    for code in range(256):
        compare("acr",8,1,16,1,0,0,code)
    return count
