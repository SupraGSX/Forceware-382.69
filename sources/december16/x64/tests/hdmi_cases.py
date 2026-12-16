"""Compare AMD64 HDMI policy against the shipped November 9 x86 code.
The object descriptors and getter execute inside Unicorn. The bus is simulated.
"""
from itertools import product
from struct import pack,unpack
from unicorn import x86_const as r
from images import check
from dp_cases import Local, MASK
from audio_cases import Screen,screen,cta,hdmi,forum,block
from link_cases import cdecl

LEGACY=[(0xc0,i) for i in (0,1,3,4,8,14,15)]+[(0xd0,9),(0xe0,4),(0xe0,6),(0xe0,7),
    (0xf0,0),(0xf0,1),(0x100,6),(0x100,8),(0x110,7),(0x110,8)]
MODERN=[(0x120,i) for i in (0,4,6)]+[(0x130,i) for i in (2,4,6,7,8)]
OTHER=[(0,0),(0xa0,1),(0x130,9),(0xe0,99)]
FAMILIES=LEGACY+MODERN+OTHER
def sym(meta,name):return int(meta["c"]["hdmi"]["exports"][name],16)
def src(meta,name):return int(meta["sections"][name]["rva"],16)

class Bridge(Screen):
    def __init__(self,p,moved,m):
        super().__init__(p,moved,m)
        self.std(0x43b8d0,0x1c000,self.is_hdmi,1)
        self.site=sym(m,"bridge") if self.wide else 0xef9f6e
    def is_hdmi(self,display):
        check(display==self.rec,"HDMI record")
        self.calls.append("detect")
        return self.hm
    def start(self,family,data,error="",rate=16500,board=0,flags=32,selected=594000,proto=1):
        self.config(data,error)
        arch,impl=family
        self.d(self.mem+(0xcf8 if self.wide else 0xb54),arch)
        self.d(self.mem+(0xcfc if self.wide else 0xb58),impl)
        self.d(self.mem+(0x1014 if self.wide else 0xe54),board)
        self.d(self.rec+0x2cfc,proto)
        self.d(self.rec+0x18,59400)
        self.d(self.rec+0x2ce0,flags)
        self.source=rate
        self.selected=selected
        self.hm=int(error!="detect")
    def close(self):
        check(not self.allocated,"bridge storage leak")
        return self.calls,self.i(self.rec+0x18)
    def test(self,*row):
        self.start(*row)
        return cdecl(self,self.site,self.mem,self.rec),self.close()
    def inline(self,row,late=False):
        self.start(*row)
        self.d(self.rec+32,0x345)
        rsp=self.frame(r15=0,rdi=self.rec,rsi=0x87)
        self.q(rsp+0x190,self.mem)
        self.d(rsp+0x44,99)
        if late:
            self.step(0x2aaf6,0x2aafe)
            check(self.i(self.rec+32)==0x341 and self.rr(r.UC_X86_REG_RSI)==99,"late bridge")
        else:
            self.step(0x27e89,0x27e94)
            check(self.rr(self.regs[0])==self.rec and self.i(rsp+0x70)==3,"early bridge")
        return self.close()

def bridge_cases(x,y,moved,meta):
    old,c=Bridge(x,moved,None),Bridge(y,moved,meta)
    good=screen(cta(hdmi(),forum()))
    rows=[]
    for fam in FAMILIES:
        for data in (good,screen(cta(hdmi(60))),screen(cta(forum())),screen()):
            rows.append((fam,data))
    for fam in ((0xe0,7),(0x110,8),(0x130,2),(0x130,8),(0x120,4),(0x130,9)):
        for err in ("alloc","read","short","overflow","mismatch","legacy","get","set","detect"):
            rows.append((fam,good,err))
        for rate,board,flags in product((0,16500,17000,22500,29700,59400,60001),(0,16500,34000),(32,36,33)):
            rows.append((fam,good,"",rate,board,flags))
        for sel,proto in product((0,24999,25000,297000,600001),(0,1,2,3,5)):
            rows.append((fam,good,"",16500,0,32,sel,proto))
        rows.append((fam,screen(cta(hdmi(),forum(120,0)))))
        rows.append((fam,screen(cta(hdmi(30),hdmi(60)))))
    for j,row in enumerate(rows):
        a,b=old.test(*row),c.test(*row)
        check(a==b,("HDMI bridge",j,row[0],row[2:],a,b))
        if j<20 or j%17==0:
            check(c.inline(row)==b[1] and c.inline(row,True)==b[1],"actual bridge detour")
    return len(rows)

class Hardware(Local):
    def __init__(self,p,moved,meta):
        super().__init__(p,moved)
        self.meta=meta
        self.g=self.mem
        self.dfp=self.g+0x3000
        self.o=self.dfp+p.ptr
        self.disp=self.g+0x6000
        self.res=self.g+0x9000
        self.sor=self.g+0xa000
        self.io=self.g+0xc000
        self.tmp=self.g+0xe000
        self.descriptor=self.base+(0x542fe0 if self.wide else 0x89be14)
        self.call(0xba5d0 if self.wide else 0x4c3060,self.dfp,self.descriptor)
        check(self.call(0xba600 if self.wide else 0x4c3090,self.o,self.descriptor)==self.dfp,"DFP cast")
        self.wp(self.dfp+(0x988 if self.wide else 0x62c),self.o)
        self.w(self.dfp+(0x101a if self.wide else 0x97a),b"\1")
        self.ext=self.dfp+(0x1ef0 if self.wide else 0x1830)
        check(self.i(self.descriptor)==self.ext-self.dfp+16,"DFP extended size")
        self.bound=self.o+(0x730 if self.wide else 0x3f4)
        self.fn=sym(meta,"applyClock") if self.wide else 0x104cc06
    def wp(self,a,b):self.w(a,pack(self.p.fm,b))
    def configure(self,fam,original=165000,hz=600000000,adapter=0,kind=0,status=0,case=""):
        i=2
        self.d(self.g+(0xcb0 if self.wide else 0x6f8),fam[0])
        self.d(self.g+(0xcac if self.wide else 0x6f4),fam[1])
        self.wp(self.g+(0x1e38 if self.wide else 0x1618),0 if case=="disp" else self.disp)
        self.wp(self.o+(0x678 if self.wide else 0x340),0 if case=="res" else self.res)
        self.d(self.o+(0x680 if self.wide else 0x344),i+int(case=="mismatch"))
        self.w(self.res+(0x94 if self.wide else 0x4c),pack("<3I",i,original,1 if case=="type" else 2))
        self.wp(self.disp+(0x200 if self.wide else 0x104),0 if case=="getter" else self.base+(0x191f00 if self.wide else 0x578670))
        self.d(self.disp+(0x1800 if self.wide else 0xc4c),{"count":5,"zero":0,"index":2}.get(case,4))
        self.wp(self.disp+(0x17e0 if self.wide else 0xc3c)+i*self.p.ptr,0 if case=="sor" else self.sor)
        self.wp(self.sor+(0xb0 if self.wide else 0x60),self.res+int(case=="wrong"))
        self.d(self.sor+(0x3c8 if self.wide else 0x218),hz)
        self.w(self.ext,pack("<4I",adapter,kind,status,0))
        self.d(self.dfp+(0x1670 if self.wide else 0xfd0),int(case=="off"))
        self.d(self.bound,0xcafebabe)
    def apply(self,packet):
        ret=cdecl(self,self.fn,self.g,self.o,self.dfp,packet)
        return ret,self.i(self.bound)
    def inline(self,packet):
        self.d(self.bound,0xcafebabe)
        sp=self.frame(rsi=self.tmp,r12=self.o,rbx=self.dfp)
        self.q(sp+0x70,self.g)
        self.w(self.tmp,pack("<III",0xbeef,MASK,packet))
        self.step(0x40a3c7,0x40a3cf)
        check(self.rr(self.regs[1])==MASK and self.rr(self.regs[2])==sp+0x60,"HDMI request restore")
        return self.i(self.bound)

def applied_cases(x,y,moved,meta):
    orig,c=Hardware(x,moved,None),Hardware(y,moved,meta)
    n=0
    def pair(packet,*row):
        nonlocal n
        for f in (orig,c):f.configure(*row)
        a,b=orig.apply(packet),c.apply(packet)
        check(a==b,("HDMI bound",row,hex(packet),a,b))
        if n%113==0:check(c.inline(packet)==a[1],"native connector rejoin")
        n+=1
    for fam in FAMILIES:
        flags=0 if fam in LEGACY else 5
        for clock,hz,rate in product((165000,180000,225000,297000,330000),
             (0,10000000,170000000,230000000,300000000,340000000,600000000,2550000000,339999999,0xffffffff),
             (0,24999,25000,300000,340000,594000,600000)):
            pair(0xa0000000|(rate<<3)|flags,fam,clock,hz)
        for cap,kind,status in product((0,2500000,230000000,300000000,600000000,637500000,12345,0xffffffff),
                                         (0,0x44504d01,0x44504d02,0xffffffff),(0,0x14)):
            rate=340000 if fam in LEGACY else 594000
            pair(0xa0000000|(rate<<3)|flags,fam,165000,600000000,cap,kind,status)
    for case in ("disp","res","mismatch","type","getter","count","zero","index","sor","wrong","off",""):
        for flag in range(8):
            for packet in (flag,0xa0000000|(594000<<3)|flag):
                pair(packet,(0x130,2),165000,600000000,230000000,0x44504d02,0,case)
    return n

class Bus(Hardware):
    def __init__(self,p,moved,meta):
        super().__init__(p,moved,meta)
        self.serial=0
        self.trace=[]
        self.events=[]
        self.slot=self.base+src(meta,"scdc.slots")
        self.q(self.g+0x1ec0,self.io)
        self.d(self.o+0x69c,3)
        self.hook(0x4fb10,self.delay,1)
        self.route(self.io,0x4c0,self.write,6)
        self.route(self.io,0x4b8,self.read,6)
        self.route(self.io,0x4e8,self.adapter,7)
        self.route(self.g,0x2b8,self.timer,4)
        self.route(self.io,0x1c8,self.own,4)
        self.route(self.o,0x348,lambda o:int(self.problem=="absent"),1)
        self.route(self.o,0x110,lambda o:15 if self.problem=="port" else 3,1)
        self.route(self.o,0x3f0,lambda g,o:int(self.problem=="busy"),2)
        self.route(self.o,0x5a8,lambda o,g:self.trace.append("select"),2)
        self.route(self.o,0x5b0,lambda o,g:self.trace.append("deselect"),2)
        self.route(self.o,0x3f8,lambda g,o:self.trace.append("release"),2)
    def route(self,obj,offset,func,n):
        a=self.mem+0x14a00+self.serial*16
        self.serial+=1
        self.w(a,b"\xcc")
        self.q(obj+offset,a)
        self.hook(a-self.base,func,n)
    def timer(self,g,t,ptr,pad):
        check(g==self.g and t==100000 and ptr>0xffffffff and pad==0,"DFP timer")
        self.timeout=ptr
        self.trace.append("timer")
    def own(self,io,port,enable,timer):
        check(io==self.io and port==3 and timer==(self.timeout if enable else 0),"DFP lock")
        self.trace.append("lock" if enable else "unlock")
        return int(self.problem=="lock")
    def adapter(self,g,io,port,addr,offset,n,dst):
        check((g,io,port,addr&255)==(self.g,self.io,3,0x80),"passive adapter address")
        if not offset:
            check(n==17,"passive identity length")
            self.trace.append("identify")
            sig=self.r(self.base+0x90e298,16)
            self.w(dst,(b"X"*16 if self.problem=="signature" else sig)+bytes([self.identity]))
            return 0x14 if self.problem=="read" else 0
        check((offset,n)==(0x1d,1),"optional maximum rate")
        self.w(dst,bytes([self.rate]))
        self.trace.append("rate")
        return 0x40 if self.problem=="optional" else 0
    def discovery(self,identity,rate,problem):
        self.trace=[]
        self.identity,self.rate,self.problem=identity,rate,problem
        self.w(self.tmp,b"\x99"*8)
        self.w(self.ext,b"\x78"*24)
        res=self.call(0x1ba0b0,self.g,self.dfp,self.tmp)
        kind=2 if identity&0xf0==0xa0 else 1
        expected={"absent":0xffff,"port":0xffff,"busy":0xffff,"lock":0x63,"read":0x14,
                  "signature":0xffff,"optional":0x40 if kind==2 else 0}.get(problem,0)
        check(res==expected,("adapter result",identity,rate,problem,hex(res),self.trace))
        trace=[] if problem in ("absent","port","busy") else ["timer","lock"]
        if trace and problem!="lock":
            trace+=["select","identify"]
            if problem not in ("read","signature") and kind==2:trace+=["rate"]
            trace+=["deselect","unlock","release"]
        check(self.trace==trace,("adapter lifecycle",self.trace,trace))
        check(self.r(self.tmp,8)==bytes([0x99 if res else kind])+b"\x99"*7,"adapter publication")
        hz=165000000 if kind==1 or res==0x40 else (rate or 120)*2500000
        fields=[hz,0x44504d00|kind,res,0] if res in (0,0x40) else [0]*4
        check(self.r(self.ext,24)==pack("<4I",*fields)+b"\x78"*8,"adapter extension")
        self.d(self.sor+0x3c8,600000000)
        cap=min(fields[0] or 600000000,600000000)
        for j in [0x341d98,0x341dac,0x341db6]:
            self.frame(rbp=self.o,r12=self.sor)
            self.step(j,j+8)
            check(self.rr(r.UC_X86_REG_RAX if j==0x341db6 else r.UC_X86_REG_RDI)==cap,"SOR cap")
    def invalidate(self,partner):
        p=self.mem+0x7000 if partner else 0
        if p:self.w(p+0x1ef0,b"\xff"*24)
        self.w(self.ext,b"\xff"*24)
        self.frame(rsi=self.dfp,r12=0x41,rax=p)
        self.step(0x1b9be1,0x1b9bf7)
        for d in [self.dfp]+([p] if p else []):
            check(self.r(d+0x1ef0,24)==bytes(16)+b"\xff"*8 and self.i(d+0x1670)==0x41,"partner discovery")
    def delay(self,n):
        check(n==2,"SCDC delay")
        self.events.append("delay")
    def write(self,g,io,bus,address,reg,value):
        check((g,io,bus,address&255)==(self.g,self.io,3,0xa8),"SCDC write ABI")
        self.events.append(("write",reg&255,value&255))
        if reg&255==0x30:return self.wr
        check(reg&255==0x20 and self.attempts,"SCDC primary")
        if self.replace:
            self.d(self.slot+24,self.i(self.slot+24)+1)
            self.replace=False
        return self.attempts.pop(0)
    def read(self,g,io,bus,address,reg,dst):
        check((g,io,bus,address&255,reg&255)==(self.g,self.io,3,0xa8,0x30),"SCDC read ABI")
        self.events.append("read")
        self.w(dst,bytes([self.config]))
        return self.rd
    def txn(self,cmd,g=None,o=None):
        self.d(self.tmp+8,cmd)
        sp=self.frame(rax=self.dfp,rbx=self.dfp,rsi=self.tmp,r12=o or self.o,rdi=17)
        self.q(sp+0x70,g or self.g)
        normal=cmd not in (0xd8434401,0xd8434402)
        self.step(0x40a349,(0x40a34f if cmd&1 else 0x40a362) if normal else 0x40a42b)
        if normal:check(self.rr(self.ax)==self.dfp and self.rr(r.UC_X86_REG_RDI)==17,"native command")
        else:check(not self.rr(r.UC_X86_REG_RDI),"private command result")
        return self.i(self.tmp+8)
    def setup(self,mode,attempts,cfg=0,rd=0,wr=0,replace=False):
        self.events=[]
        self.attempts=list(attempts)
        self.rd,self.wr,self.config,self.replace=rd,wr,cfg,replace
        sp=self.frame(rdi=self.g,r13=self.io,rbp=mode|0x400)
        self.q(sp+0x90,self.o)
        self.step(0x32e499,0x32e4c2)
        trace=[]
        for k,status in enumerate(attempts):
            if k:trace.append("delay")
            trace.append(("write",0x20,mode))
        trace.append("read")
        if cfg&1 and not rd:trace.append(("write",0x30,cfg&~1))
        check(self.rr(self.ax)==attempts[-1] and self.events==trace and not self.attempts,
              ("SCDC trace",self.events,trace,self.rr(self.ax)))
def adapter_cases(x,y,moved,meta):
    c=Bus(y,moved,meta)
    n=0
    for identity,rate,problem in product((0,0xa0,0xa1,0xaf,0xb0,0xff),(0,1,66,120,136,240,255),
                            ("","signature","read","optional","absent","busy","lock","port")):
        c.discovery(identity,rate,problem)
        n+=1
    c.invalidate(False)
    c.invalidate(True)
    return n

def allocation_cases(x,y,moved,meta):
    c=Local(y,moved)
    buf=c.mem+0x2000
    trace=[]
    def alloc(n):
        check(n==0x1f00,"DFP size")
        trace.append("alloc")
        return buf
    def clear(a,b,n):
        check((a,b,n)==(buf,0,0x1f00),"DFP clear extent")
        c.w(buf,bytes(n))
        trace.append("clear")
        return a
    def free(a):
        check(a==buf,"DFP release")
        trace.append("free")
    for site,fn,n in [(0x118200,alloc,1),(0x47890,clear,3),(0x5e8d0,clear,3),
                      (0x5ddb0,free,1),(0x118260,free,1),(0x1b77f0,lambda o:0,1),
                      (0x43f240,lambda o:failure,1)]:
        c.hook(site,fn,n)
    for factory,failure in product((0xbb5d0,0xba810),(0,0x51)):
        trace.clear()
        c.w(buf-16,b"\xa5"*0x1f20)
        c.q(c.mem,0x77)
        rv=c.call(factory,c.mem,0,c.base+0x542fe0,0)
        expect=["alloc","clear"]
        if failure:expect+=(["clear"] if factory==0xbb5d0 else [])+["free"]
        check(rv==failure and trace==expect,("DFP lifetime",hex(factory),rv,failure,trace))
        check(c.r(buf-16,16)+c.r(buf+0x1f00,16)==b"\xa5"*32 and c.r(buf+0x1ef0,16)==bytes(16),"DFP bounds")
        if not failure:
            check(c.ptr(c.mem)==buf and c.ptr(buf+0x988)==buf+8 and c.ptr(buf)==c.base+0x543008,"DFP result")
    return 4

def scdc_cases(x,y,moved,meta):
    c=Bus(y,moved,meta)
    arm,end=0xd8434401,0xd8434402
    for cmd in (0,1,2,4,5,7,0xd8434400,0xd8434403,0xa0000005,0xffffffff):
        check(c.txn(cmd)==cmd,"SCDC native command mutation")
    n=0
    for cfg,rd,wr,steps in product((0,1,2,3,0xfe,0xff),(0,0x20),(0,0x78),([0],[20,0],[20,20,0],[20,20,20])):
        check(c.txn(arm)==1,"ARM")
        c.setup(3,steps,cfg,rd,wr)
        if not steps[-1]:c.setup(3,[20],cfg,rd,wr)
        check(c.txn(end)==(2 if steps[-1] else 1) and c.txn(end)==2,"SCDC primary latch")
        n+=1
    for mode in range(3):
        check(c.txn(arm)==1,"ARM lower rate")
        c.setup(mode,[0])
        check(c.txn(end)==2,"lower rate cannot confirm")
    c.setup(3,[20])
    check(c.txn(arm)==1,"ARM generation")
    c.setup(3,[0],replace=True)
    check(c.txn(end)==2,"generation isolation")
    for g,o in [(c.g,c.o),(c.g+(1<<32),c.o),(c.g,c.o+(1<<32))]:
        check(c.txn(arm,g,o)==1,"64-bit ARM")
    c.setup(3,[0])
    check(c.txn(end,c.g+(1<<32),c.o)==2 and c.txn(end,c.g,c.o+(1<<32))==2 and c.txn(end)==1,"pointer collision")
    for i in range(32):check(c.txn(arm,c.g+i)==1,"slot reserve")
    check(c.txn(arm,c.g+32)==2 and c.txn(arm)==1,"slot exhaustion")
    for i in range(32):check(c.txn(end,c.g+i)==2,"slot cleanup")
    c.d(c.slot,1)
    check(c.txn(arm)==2,"busy SCDC lock")
    c.d(c.slot,0)
    return n

def compare(x,y,moved,meta):
    return {fn.__name__:fn(x,y,moved,meta) for fn in (bridge_cases,applied_cases,allocation_cases,adapter_cases,scdc_cases)}

class Mode(Local):
    def __init__(self,p,moved,mp):
        super().__init__(p,moved)
        self.mp=mp
        self.pdev=self.mem
        self.phys=self.mem+0x3000
        self.handle=self.mem+0x5000
        self.state=self.mem+0x7000
        self.q(self.pdev+8,self.handle)
        self.q(self.pdev+0xbe8,self.state)
        self.d(self.pdev+0x114,0xbeef)
        self.d(self.pdev+0x90,0x1122)
        self.d(self.pdev+0xb8,0x3344)
        self.d(self.phys,MASK)
        self.import_call(0x85b490,1,self.io,7)
        self.stop_at([0x4669d,0x50f8f,0x51619,0x5161f,0x5041d,0x516a3,0x51c78,0x51fb5])
    def io(self,h,code,inbox,n,output,length,count):
        length&=0xffffffff
        check(h==self.handle and count>0xffffffff,"display I/O")
        self.d(count,0)
        if code==0x232ee0:
            check(n==16 and length==4 and self.r(inbox,8)==pack("<II",0x782e,8)
                      and self.r(self.ptr(inbox+8),8)==pack("<II",14,MASK),"output identification")
            self.tr.append("identify")
            self.d(output,self.ident)
            return int(self.error=="identify")
        check(code==0x80362000 and n==8 and length==32 and self.ptr(inbox)==output,"RM packet")
        check(self.r(output,12)==pack("<3I",0x1122,0x3344,0x730293) and self.i(output+24)==12,"RM mode request")
        packet=self.ptr(output+16)
        check(self.r(packet,8)==pack("<II",0xbeef,MASK),"mode address")
        cmd=self.i(packet+8)
        which={0xd8434401:"arm",0xd8434402:"end"}[cmd]
        self.tr.append(which)
        if self.error!=which:
            result=self.mp.txn(cmd)
            self.d(packet+8,result)
        self.d(output+28,int(self.error==which))
    def guard(self,clock,ident,proto,error):
        self.ident=ident
        self.error=error
        self.tr=[]
        a=self.state+(0x59+1)*16
        self.d(a,proto)
        self.d(self.phys+24,clock)
        sp=self.frame(rdi=self.pdev,rbp=self.phys,r15=1)
        self.d(sp+128,MASK)
        self.step(0x4663f,0x4669d)
        target=proto
        if proto in (1,2,5):
            if clock>165000 and (ident&3!=3 or error):target=5
            elif proto==5:target=1
        check(self.i(a)==target and self.rr(self.regs[2])==MASK,("DVI versus HDMI",clock,ident,proto,error))
    def attempt(self,clock,ident,ok,setup,error):
        self.tr=[]
        self.error=error
        self.ident=ident
        self.mp.w(self.mp.slot,bytes(1288))
        sp=self.frame(r15=0,rbx=self.pdev,r12=self.phys,r14=self.mem+0xb000)
        self.d(self.phys+0x34,clock)
        self.step(0x50418,0x5041d)
        check(not self.i(sp+0x70) and self.r(sp+0x668,1)==b"\0","SCDC initialization")
        high=clock>34000 and ident&3==3 and error!="identify"
        armed=high and error!="arm"
        trace=["identify"] if clock>34000 else []
        if high:trace+=["arm"]
        if high and not armed:
            self.step(0x50f88,0x51619)
            ok=False
        else:
            self.step(0x50f88,0x50f8f)
            check(bool(self.r(sp+0x668,1)[0])==armed,"armed marker")
            if armed:
                trace.append("end")
                if setup=="ok":self.mp.setup(3,[20,0],cfg=1)
                elif setup=="bad":self.mp.setup(3,[20,20,20])
            self.step(0x5160b if ok else 0x5160f,0x51619)
        result=bool(self.rr(r.UC_X86_REG_BL))
        check(result==(ok and (not armed or (setup=="ok" and error!="end"))) and self.tr==trace,
              ("paired display mode",clock,ident,ok,setup,error,result,self.tr,trace))
        check(not self.r(sp+0x668,1)[0] and self.rr(self.regs[0])==self.phys,"end before cleanup")
    def many(self,items):
        sp=self.frame(rbp=0,r12=0)
        self.q(sp+0x1c0,self.state)
        self.step(0x5169b,0x516a3)
        self.d(sp+0x1e8,0x12345678)
        for success in items:
            self.rw(self.ax,success)
            self.step(0x51c71,0x51c78)
        self.step(0x51fad,0x51fb5)
        check(self.rr(r.UC_X86_REG_DIL)==int(all(items)) and self.rr(r.UC_X86_REG_RSI)==self.state and
              self.rr(r.UC_X86_REG_RBP)==4*len(items) and self.rr(r.UC_X86_REG_R12)==len(items) and
              self.i(sp+0x1e8)==0x12345678,"retain all mode failures")

def handshake(mini,disp,moved,meta):
    mp=Bus(mini,moved,meta)
    mode=Mode(disp,moved,mp)
    guards,attempts,groups=0,0,0
    for row in product([165000,165001,594000],range(8),[0,1,2,3,5],["","identify"]):
        mode.guard(*row)
        guards+=1
    for row in product([0,34000,34001,59400],[0,1,2,3,7],[0,1],["ok","bad","missing"],["","arm","end","identify"]):
        mode.attempt(*row)
        attempts+=1
    for count in range(5):
        for items in product([0,1],repeat=count):
            mode.many(items)
            groups+=1
    return dict(guard=guards,paired=attempts,multiple_outputs=groups)
