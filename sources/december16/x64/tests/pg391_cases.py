"""Run the November x86 and AMD64 PG call sites with identical BIOS rows."""
from falcon import Machine,U
from images import check
from itertools import product
from struct import pack
from unicorn import x86_const as rr

class PG(Machine):
    def __init__(self,p,moved,meta):
        super().__init__(p,moved,int(meta["dpu"]["provider"],16))
        a=self.wide
        self.pg=self.mem+0x6000
        self.eng=self.mem+0x7000
        self.ms=self.mem+0x7400
        self.di=self.mem+0x7800
        self.bios=self.mem+0x8000
        self.rom=self.mem+0xa000
        self.pmu=self.mem+0xc000
        self.cmd=self.mem+0xd000
        self.seq=self.mem+0xd100
        self.time=self.mem+0xd200
        self.perf=self.mem+0x24000
        self.u.mem_map(self.perf,0x24000)
        self.tail=self.eng+(0x258 if a else 0x180)
        self.slot=self.eng+(0x178 if a else 0xbc)
        self.marker=self.base+(int(meta["pg_marker"],16) if a else 0x10495a0)
        self.old=self.base+(0xa5940 if a else 0x4b0660)
        self.current=self.perf+(0x21110 if a else 0x20074)
        self.sel=self.ms+(0xbc if a else 0x60)
        self.etype=self.eng+(0x188 if a else 0xc4)
        self.caps=self.eng+(0x1b8 if a else 0xe4)
        self.flags=self.pg+(0x7cc if a else 0x548)
        self.rows=self.pg+(0x684 if a else 0x424)
        self.ix=self.pg+(0x2a8 if a else 0x158)
        self.tx=self.pg+(0x1c0 if a else 0xe4)
        self.bofs=self.bios+(0x9f0 if a else 0x5ec)
        self.put(self.g+(0x1f78 if a else 0x16b8),self.pg)
        self.put(self.g+(0x1ea8 if a else 0x1650),self.bios)
        self.put(self.g+(0x1e80 if a else 0x163c),self.perf)
        self.put(self.g+(0x1ef0 if a else 0x1674),self.pmu)
        self.put(self.bios+(0x840 if a else 0x440),self.rom)
        self.d(self.bios+(0x848 if a else 0x444),0x1000)
        self.d(self.bios+(0x1b80 if a else 0x1764),0x1000)
        self.d(self.bofs,0x100)
        self.d(self.bofs+12,0x200)
        self.put(self.pg+(0x4c8 if a else 0x278),self.eng)
        self.put(self.pg+(0x7a8 if a else 0x530),self.ms)
        self.put(self.pg+(0x7b8 if a else 0x538),self.di)
        self.index=self.stub(self.get,3)
        self.format=self.stub(self.request,4)
        self.send=self.stub(self.submit,10)
        self.put(self.pmu+(0x340 if a else 0x1a4),self.send)
        self.callback=self.mem+0x11000
        self.put(self.ix,self.index)
        self.put(self.tx,self.format)
        self.dimask=self.di+(0x8c if a else 0x48)
        self.stop_at([self.end-self.base])
    def setup(self,die,selector=0,valid=True):
        self.setlate(die)
        self.put(self.slot,self.marker if die==8 else self.old)
        self.w(self.tail,bytes(64))
        if die==8:self.w(self.tail+16,pack("<8I",0x33475039,0,*([1]*6)))
        self.w(self.rom+0x100,bytes([16 if valid else 15,7,9,5])+bytes(3))
        self.w(self.rom+0x200,bytes([48,9])+bytes(6)+bytes([selector]))
        for i in range(5):
            self.w(self.rom+0x107+9*i,bytes((17,))+bytes(7)+bytes([i&((1<<(selector+1))-1)]))
        self.d(self.etype,4)
        self.d(self.sel,2)
        self.d(self.caps,0x3fff)
        self.d(self.flags,10)
        self.d(self.current-8,4)
        self.d(self.current,3)
        self.idx=1
        self.status=0
        self.fail_after=1
        self.d(self.dimask,0)
        self.w(self.rows,bytes(96))
        self.put(self.ix,self.index)
        self.put(self.tx,self.format)
    def get(self,g,pg,state):
        check((g,pg)==(self.g,self.pg),"PG index owner")
        self.events.append(("index",state&U))
        return 0xa1b20000|self.idx
    def request(self,g,pg,request,sync):
        check((g,pg)==(self.g,self.pg),"PG request owner")
        self.events.append(("format",self.r(request,40),sync&255))
        return self.status
    def submit(self,g,p,c,r,d,q,cb,context,seq,timer):
        check((g,p)==(self.g,self.pmu),"PG submit owner")
        check((seq,timer)==(self.seq,self.time),"PG completion pointers")
        check(cb==self.callback or not cb,"PG callback")
        self.events.append((self.r(c,self.r(c+1,1)[0]),r,d,q&U,bool(cb),context))
        return self.status if len(self.events)>=self.fail_after else 0
    def send_command(self,body,adaptive=False,callback=False):
        self.w(self.cmd,b"\xee"*64)
        self.w(self.cmd,body)
        args=(self.g,self.pmu,self.cmd,0,0,0,self.callback if callback else 0,0,self.seq,self.time)
        if self.wide:
            sp=self.frame(rcx=args[0],rdx=args[1],r8=args[2],r9=0,rdi=self.pmu,rbp=self.pmu)
            self.w(sp+32,pack("<6Q",*args[4:]))
            self.step(0x4b5260 if adaptive else 0x391d4a,0x4b5266 if adaptive else 0x391d50)
            status=self.readreg("eax")
        else:
            sp=self.frame(eax=self.send,edx=self.send)
            self.w(sp,pack("<10I",*args))
            self.advance(0x819444 if adaptive else 0x727d92,0x81944a if adaptive else 0x727d98,40)
            status=self.readreg("ebp" if adaptive else "ebx")
        return status,self.r(self.cmd,64),list(self.events)
    def update(self,pst,reset):
        if self.wide:
            self.prepare(self.g,self.pg,pst,reset)
            end=self.run(0x391f40,0x391f6c)
            if end==self.base+0x391f6c:
                check(self.readreg("rdx")==self.pg,"PG update resume")
                status=0
            else:
                check(end==self.end and self.rr(self.sp)==self.top+8,"PG early return")
                status=self.readreg("eax")
        else:
            self.prepare(pst,reset)
            self.reg(edi=self.g,esi=self.pg)
            end=self.run(0x727ee0,0x727ee5)
            if end==self.base+0x727ee5:status=0
            else:
                check(end==self.end and self.rr(self.sp)==self.top+12,"x86 PG early return")
                status=self.readreg("eax")
        return status,self.r(self.tail,16),list(self.events)
# Runtime BIOS and control state, including real exits on both architectures.
class Policy(PG):
    def __init__(self,p,moved,meta):
        super().__init__(p,moved,meta)
        a=self.wide
        self.volt=self.mem+0xf000
        self.put(self.g+(0x1eb8 if a else 0x1658),self.volt)
        self.put(self.bios+(0x3a0 if a else 0x1d4),self.stub(self.table,2))
        self.put(self.bios+(0x1d8 if a else 0xf0),self.stub(self.read,5))
        self.put(self.volt+(0x228 if a else 0x118),self.stub(self.domain,3))
        self.version=0x20
        self.rails=3
        self.inject=0
        self.history=[]
    def table(self,b,out):
        check(b==self.bios,"PSI owner")
        self.history.append("table")
        self.d(out,0 if self.inject==2 else 0x457)
        return 0x83 if self.inject==1 else 0
    def read(self,b,out,addr,zero,fmt):
        check((b,addr&U,zero&U,self.r(fmt,3))==(self.bios,0x457,0,b"1b\0"),"PSI schema")
        self.history.append("read")
        self.d(out,self.version)
        return 0x72 if self.inject==3 else 0
    def domain(self,g,v,i):
        check(g==self.g and v==self.volt and i in (1,2),"PSI rail")
        self.history.append(i)
        return 0 if i&self.rails else 255
    def parse(self,i,flags):
        row=self.rows+4+16*i
        if self.wide:
            sp=self.frame(rbx=row,rbp=self.bios,edi=i)
            self.d(sp+0x30,flags)
            self.step(0x4b382d,0x4b3837)
        else:
            sp=self.frame(esi=row,ebx=self.bios,ebp=i)
            self.d(sp+0x10,flags)
            self.step(0x817f82,0x817f8c)
        check(self.r(row-4,1)==b"\1" and self.i(row)==0x3fff,"native row")
    def parsed(self,count):
        end=self.rows+4+16*count if count else self.pg
        if self.wide:
            sp=self.frame(rbx=end,rbp=self.bios,edi=count,eax=0)
            self.step(0x4b3890,0x4b3898)
        else:
            sp=self.frame(esi=end,ebx=self.bios,ebp=count)
            self.advance(0x817fdd,0x817fe2,12)
        check(self.readreg("eax")==0,"parse result")
    def word(self,i,value):
        if self.wide:
            sp=self.frame(rsi=self.g,rbx=self.pg,eax=0xffff0000|i)
            addr=sp+0x98
            self.d(addr,value)
            self.step(0x39206f,0x392076)
            check(self.readreg("r11")==self.readreg("rcx")==i,"profile index")
        else:
            sp=self.frame(edi=self.g,esi=self.pg,eax=0xffff0000|i)
            addr=sp+20
            self.d(addr,value)
            self.step(0x727fc1,0x727fc7)
            check(self.readreg("eax")==i and self.readreg("edx")==i+0x43,"x86 index")
        return self.i(addr)
    def clock(self,value):
        if self.wide:
            sp=self.frame(rsi=self.g,rdi=self.pg)
            self.d(sp+0xc0,value)
            self.step(0x3924b8,0x3924c1)
            check(self.readreg("r8")==value,"clock replay")
        else:
            sp=self.frame(edi=self.g,esi=self.pg)
            self.d(sp+0x48,value)
            self.step(0x728325,0x72832f)
            check(self.readreg("eax")==value,"x86 clock")
    def latency(self,clock,eligible,minimum):
        display=self.mem+0x13000
        if self.wide:
            sp=self.frame(r15=self.g,r13=self.pg,eax=4)
            self.put(sp+0x98,display)
            self.byte(sp+0x90,0x55)
            self.step(0x204aac,0x204ac6)
            reset=self.r(sp+0x90,1)
            self.reg(rbx=111,r9d=eligible)
            self.byte(sp+0x90,clock)
            self.byte(sp+0x20,eligible)
            self.step(0x204b4f,0x204b54)
            t=self.readreg("rbx")
            self.reg(rdx=minimum,rcx=377)
            self.step(0x204b8d,0x204b9c)
            m=self.readreg("rdx")
        else:
            sp=self.frame(edi=self.g)
            self.d(sp+0x44,self.g)
            self.d(sp+0x34,self.pg)
            self.byte(sp+0x14,0x55)
            self.advance(0x5d9152,0x5d9159,-4)
            self.reg(esp=sp,esi=111,ebx=0)
            reset=self.r(sp+0x14,1)
            self.byte(sp+0x14,clock)
            self.byte(sp+0x13,eligible)
            self.d(sp+0x1c,display)
            self.step(0x5d91d3,0x5d91d9)
            t=self.readreg("esi")+(self.readreg("ebx")<<32)
            self.d(display+0x260,minimum)
            self.reg(ecx=display)
            self.step(0x5d91fe,0x5d9219)
            m=self.readreg("eax")+(self.readreg("ecx")<<32)
        return reset,t,m
    def trial(self,die,sel,flags,idx,clock,enabled,threshold,valid,controller_id):
        self.setup(die,sel,valid)
        self.d(self.dimask,2*enabled)
        self.d(self.sel,controller_id)
        self.idx=idx
        self.byte(self.rom+0x107+9*3+8,flags)
        self.d(self.tail+52,1)
        out=[]
        for i in range(5):
            self.parse(i,17)
            out.append(self.r(self.tail+16,40))
        self.parsed(5)
        out.append(self.r(self.tail+16,40))
        out.append(self.word(idx,2))
        out.append(self.latency(clock,enabled,threshold))
        self.clock(clock)
        out.extend([self.word(idx,2),self.latency(clock,enabled,threshold),self.r(self.tail+16,40)])
        out.append(list(self.events))
        return out
class Factory(PG):
    def __init__(self,p,moved,meta):
        super().__init__(p,moved,meta)
        a=self.wide
        self.n=8 if a else 4
        self.obj=self.mem+0x11000
        self.output=self.mem+0x12300
        self.put(self.obj+self.n,self.obj+0x80)
        self.put(self.obj+0x80+2*self.n,self.stub(self.bind,2))
        for wide,narrow,fn,n in [(0x118200,0x50fee0,self.alloc,1),(0x47890,0x461440,self.clear,3),
            (0xba5d0,0x4c3060,self.init,2),(0xba600,0x4c3090,self.cast,2),
            (0x4b1f10,0x816b20,self.construct,1),(0x1b7840,0x840130,self.complete,1),
            (0x5ddb0,0x474aa0,self.free,1)]:
            self.h(wide if a else narrow,fn,n)
    def alloc(self,length):
        check(length&U==self.length,("engine size",length,self.length))
        self.events.append("alloc")
        return 0 if self.error==1 else self.eng
    def clear(self,d,z,n):
        check((d,z,n)==(self.eng,0,self.length),"engine zero extent")
        self.events.append("clear")
        self.w(d,bytes(n))
        return d
    def init(self,e,t):
        check(e==self.eng and t==self.base+(0x89fc70 if self.wide else 0xbc63e0),("engine class",hex(t-self.base)))
        self.events.append("init")
    def cast(self,p,t):
        check(p==self.pg and t==self.base+(0x862900 if self.wide else 0xb8d1bc),("engine parent",hex(t-self.base)))
        self.events.append("parent")
        return self.obj
    def bind(self,base,field):
        check((base,field)==(self.obj+0x80,self.eng+self.n),"engine bind")
        self.events.append("bind")
    def construct(self,e):
        check(e==self.eng,"engine ctor")
        self.events.append("ctor")
        self.put(self.slot,self.old+int(self.other))
    def complete(self,field):
        check(field==self.eng+self.n,"engine base")
        self.events.append("finish")
        return 0x57 if self.error==2 else 0
    def free(self,e):
        check(e==self.eng and not any(self.r(e,self.length)),"clear before free")
        self.events.append("free")
    def trial(self,die,error,other):
        self.setup(die)
        self.error,self.other=error,other
        self.length=(0x258 if self.wide else 0x180)+(16 if die==7 else 64)
        self.w(self.eng,b"\xea"*0x300)
        self.put(self.output,self.rom)
        if self.wide:
            self.frame(rcx=self.output,rdx=self.pg,rdi=self.g)
            self.step(0x39288b,0x392890)
        else:
            self.reg(ebp=self.g)
            self.call(0x10495b7,self.output,self.pg)
        code=self.readreg("eax")
        check(code==(0,0x51,0x57)[error],("engine status",code))
        check(self.ptr(self.output)==(self.rom if error else self.eng),"engine publication")
        check(self.r(self.eng+self.length,12)==b"\xea"*12,"engine allocation extent")
        if not error:
            check(self.ptr(self.slot)==(self.marker if die==8 and not other else self.old+int(other)),"engine trampoline")
        return code,self.r(self.tail,64),list(self.events)
def verify(x,p,moved,meta):
    from collections import Counter
    counts=Counter()
    def compare(key,case,a,b):
        if a!=b:
            pos=next((i for i,(l,r) in enumerate(zip(a,b)) if l!=r),0)
            raise ValueError((key,case,pos,a[pos],b[pos]))
        counts[key]+=1
    pair=[Factory(z,moved,meta) for z in (x,p)]
    for case in product((7,8),range(3),(False,True)):
        compare("engine",case,*(c.trial(*case) for c in pair))
    pair=[Policy(z,moved,meta) for z in (x,p)]
    boards=[(6,0,True),(7,0,True),(7,1,True),(7,0,False),(8,0,True),(8,2,True),(8,1,False)]
    for board in boards:
        for case in product((0,1,2),(0,1,2,255,256,0xa57d0000,0xa57d0101,0xa57d0201,0xa57d0dff), (0,63)):
            reset,value,err=case
            body=pack("<4HI7I",0x2803,0x2174,6,3,reset,value,0x32789621,0,0,0,0,0)
            out=[]
            for c in pair:
                c.setup(*board)
                c.status=err
                out.append(c.send_command(body))
            compare("profile",board+case,*out)
        for case in product((0,5,6,9,10,11),(0,3,6,0x3fff,0x4000),(None,0,2,5,0x3fff,U,0x4000)):
            flags,caps,policy=case
            body=pack("<4H8I",0x2803,0,6,4,0,flags,0,0,0,0,0,0)
            out=[]
            for c in pair:
                c.setup(*board)
                c.d(c.caps,caps)
                if policy is not None:c.w(c.tail,pack("<II",0x31475039,policy))
                out.append(c.send_command(body))
            compare("features",board+case,*out)
        for case in product((0,1),(0,15,16),(0,3,6),(0,0x3fff,0x4000,U),(0,71)):
            reset,pst,idx,mask,rc=case
            out=[]
            for c in pair:
                c.setup(*board)
                c.status=rc
                c.idx=idx
                c.d(c.rows+4+16*idx,mask)
                out.append(c.update(pst,reset))
            compare("state_update",board+case,*out)
    for case in product((6,7,8),(0,1,2),(1,3,5,8),(0,3,6),(0,1),(0,1),(20,0xfffffffe)):
        compare("controllers",case,*(c.trial(*case,True,2) for c in pair))
    for case in product((7,8),(0,2),(False,True),(1,2)):
        die,sel,valid,active=case
        compare("table_guard",case,*(c.trial(die,sel,1,1,1,1,240,valid,active) for c in pair))
    def psi(die,body,cb,version=32,rails=3,inject=0,fail=0):
        for c in pair:
            c.setup(die)
            c.history=[]
            c.inject,c.version,c.rails=inject,version,rails
            c.status=0x68 if fail else 0
            c.fail_after=fail
            yield (*c.send_command(body,True,cb),list(c.history))
    for case in product((6,7,8),(0,1,7,8),(16,32,48),range(4),range(4),range(3)):
        die,controllers,version,rails,inject,fail=case
        body=pack("<4H6I",0x2003,0,14,0,0x11338572,0x90231928,2000,200,controllers,0)
        compare("psi_startup",case,*psi(die,body,False,version,rails,inject,fail))
    for case in product((6,7,8),(1,2,3,4),range(4),(20,30,200000,0),(False,True)):
        die,op,idx,legacy,cb=case
        body=pack("<4H6I",0x2003,0,14,op,idx,legacy,0,0,0,0)
        compare("psi_command",case,*psi(die,body,cb))
    return dict(counts)
