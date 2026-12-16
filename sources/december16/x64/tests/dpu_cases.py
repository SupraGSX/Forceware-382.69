"""Exercise the final x86 sites and AMD64 ports with the same wire data."""
from itertools import product
from struct import pack
from falcon import Machine,U,check

class DPU(Machine):
    def __init__(self,pe,moved,late):
        super().__init__(pe,moved,late)
        a=self.wide
        self.dpu,self.iface,self.falcon,self.fw,self.disp,self.ctx,self.cfg,self.buf,self.msg=[self.mem+t for t in (0x6000,0x6900,0x7000,0x7800,0x8000,0xa000,0xc000,0xc100,0xc800)]
        self.slots=[self.mem+0xd000,self.mem+0xf000]
        self.desc=self.disp+(0x1cf8 if a else 0xf70)
        self.sel=self.disp+(0x1d48 if a else 0xfb0)
        self.state=self.ctx+(0x1020 if a else 0xffc)
        self.data=self.ctx+(0xe4 if a else 0xc0)
        self.put(self.dpu+(0x1c0 if a else 0xe0),self.iface)
        self.put(self.iface+(0xf0 if a else 0x78),self.falcon)
        self.put(self.disp+(0x1cb0 if a else 0xf2c),self.dpu)
        self.put(self.g+(0x3b8 if a else 0x1dc),self.stub(self.read32,4))
        self.put(self.g+(0x380 if a else 0x1c0),self.stub(self.write32,5))
        self.put(self.dpu+(0x430 if a else 0x23c),self.stub(self.parse,3))
        self.put(self.dpu+(0x1f8 if a else 0xfc),self.stub(self.complete,3))
        self.put(self.cfg+0x28,self.buf)
        self.h(0x616c0 if a else 0x477860,lambda x,y:self.events.append(("error",x,y&U)),2)
        self.h(0x470e0 if a else 0x460d10,self.copy,3)
        self.initial=bytes((i*53+(i>>4)*73+19)&255 for i in range(0x1cb8))
        self.shadow=bytes((i*37+11)&255 for i in range(0xcb8))
    def config(self,die=7,mismatch=0):
        self.setlate(die)
        a=self.wide
        self.put(self.falcon+(0x370 if a else 0x1c0),self.fw if mismatch!=1 else 0)
        self.d(self.fw+12,0x01698d1a+(mismatch==2))
        self.d(self.falcon+(0x4d0 if a else 0x2e0),1+(mismatch==3))
        self.d(self.falcon+(0x3f0 if a else 0x220),0x627000+(mismatch==4))
        self.d(self.disp+(0x1788 if a else 0xc0c),4+(mismatch==5))
    def parse(self,g,d,p):
        check((g,d)==(self.g,self.dpu),"queue parser")
        self.events.append(("parse",self.r(p,32 if p==self.msg else 24)))
        return self.rc
    def complete(self,g,d,w):
        check((g,d)==(self.g,self.dpu),"queue owner")
        self.events.append(("complete",w&0xffff))
    def read32(self,g,x,y,z):
        check((g,x,y)==(self.g,0,0),"DPU read arguments")
        self.events.append(("read",z&U))
        return self.mmio if z==0x627094 else self.mmio^(z&U)
    def write32(self,g,x,y,z,v):
        check((g,x,y)==(self.g,0,0),"DPU write arguments")
        self.events.append(("write",z&U,v&U))
    def queues(self,board,msg,rc):
        self.config(*board)
        a=self.wide
        self.rc=rc
        self.w(self.msg,msg)
        ready=self.falcon+(0x430 if a else 0x260)
        self.d(ready,0)
        rc=self.call(0x43ff60 if a else 0x7b7e90,self.g,self.dpu,self.msg)
        check(self.r(self.msg,32)==msg,"immutable DPU init")
        return rc&U,self.i(ready),list(self.events)
    def initial_queue(self,board):
        self.config(*board)
        a=self.wide
        field=self.buf+(0x1e4 if a else 0x124)
        self.d(field,0x1234)
        if a:
            self.frame(rsi=self.cfg,rbp=self.g,rbx=self.falcon)
            self.step(0x440068,0x440071)
            check(self.readreg("r8")==self.buf,"message queue base")
        else:
            self.frame(esi=self.falcon,ebx=self.g,ebp=self.cfg)
            self.step(0x7b7f49,0x7b7f4f)
            check(self.readreg("ecx")==self.buf,"message queue base")
        return self.i(field)
    def irq(self,die,mask,mmio):
        self.config(die)
        self.mmio=mmio
        if self.wide:
            self.frame(rsi=self.g,rdi=mask,rbx=0x1102,r14=1,r12=0,r13=0)
            self.step(0x298a87,0x298ad0)
            changed=self.readreg("ebx")
            self.frame(rsi=self.g)
            self.step(0x33f029,0x33f031)
            enable=self.i(self.rr(self.sp)+0x20)
        else:
            self.frame(esi=self.g,ebx=mask,ebp=0x1102)
            self.step(0x657b32,0x657b75)
            changed=self.readreg("ebp")
            self.frame(esi=self.g)
            self.advance(0x6e1668,0x6e1672,-8)
            enable=self.i(self.rr(self.sp)+4)
        return changed,enable,list(self.events)
    def route(self,die,mmio,rc):
        self.config(die)
        self.mmio=mmio
        if self.wide:
            self.frame(rdi=self.g,rax=rc)
            self.step(0x2991b2,0x2991b7)
        else:
            self.frame(esi=self.g,eax=rc)
            self.step(0x65813f,0x658145)
        return self.readreg("ebx"),list(self.events)
    def head(self,board,msg):
        self.config(*board)
        a=self.wide
        self.d(self.disp+(0x184c if a else 0xc74),0xaaaaaaaa)
        if a:
            sp=self.frame(r12=self.g,rbx=self.disp,r13=self.dpu)
            self.w(sp+0x68,msg)
            self.step(0x299800,0x29980d)
            return self.r(sp+0x68,28)
        sp=self.frame(esi=self.g,edi=self.disp,ebx=self.dpu)
        self.w(sp+0x48,msg)
        self.step(0x6586b7,0x6586c3)
        return self.r(sp+0x48,24)+pack("<I",self.readreg("edx"))
    def alloc(self,board):
        self.config(*board)
        if self.wide:
            self.frame(rdi=self.g,rbp=self.dpu)
            self.step(0x298fcc,0x298fd2)
            return self.readreg("r8")
        sp=self.frame(esi=self.g,ebp=self.dpu)
        self.advance(0x657f9d,0x657fa2,-4)
        return self.i(sp-4)
    def stateview(self,board,unload,index,prior,small):
        self.config(*board)
        a=self.wide
        for j,x in enumerate(self.slots):
            desc=self.desc+j*(40 if a else 32)
            m=self.mem+0x13000+j*128
            self.put(desc,m)
            self.d(m+0x20,0x1cb7 if j==small else 0x1cb8)
            self.put(desc+(0x18 if a else 0x14),x)
            self.w(x,self.initial if j==0 else self.initial[::-1])
        self.w(self.data,self.shadow)
        self.byte(self.sel,index)
        self.put(self.state,self.slots[prior]+0x1000 if prior<2 else self.ctx+0x80)
        src=self.slots[index]
        if unload and a:
            self.frame(rbp=self.g,rdi=self.disp,rbx=self.ctx,rcx=self.data,rdx=src,r8=0xcb8)
            self.step(0x299379,0x2993b5)
        elif unload:
            sp=self.frame(ebp=self.g,esi=self.disp,edi=self.ctx,eax=src)
            self.advance(0x6582a2,0x6582e8)
        elif a:
            self.frame(rbp=self.g,rbx=self.disp,rdi=self.ctx,rcx=src)
            self.step(0x341bb9,0x341bc0)
        else:
            sp=self.frame(esi=self.disp,edi=self.ctx,eax=src)
            self.put(sp+12,self.g)
            self.step(0x6e3b64,0x6e3b6e)
        state=self.ptr(self.state)
        view=(state-self.mem if state in self.slots+[x+0x1000 for x in self.slots] else "old")
        check(self.r(src,0x1000)==(self.initial if index==0 else self.initial[::-1])[:0x1000],"input must stay intact")
        return (view,self.r(self.data,0xcb8),self.r(self.sel,1),*(self.r(x,0x1cb8) for x in self.slots))

def verify(old,new,moved,meta):
    pair=[DPU(pe,moved,int(meta["dpu"]["provider"],16)) for pe in (old,new)]
    tally={}
    def compare(fn,*args):
        x,y=[getattr(t,fn)(*args) for t in pair]
        if x!=y:
            if fn=="stateview":
                diffs=[j for j in range(len(x)) if x[j]!=y[j]]
                raise ValueError((fn,args,diffs,x[0],y[0]))
            raise ValueError((fn,args,x,y))
        tally[fn]=tally.get(fn,0)+1
        return y
    dies=(0,2,7,8)
    boards=list(product(dies,range(6)))
    pattern=bytearray(pack("<IHHIHHIHHIHH",0x42002,0x200,0xcdef,0x4000,0x100,0,0x8000,0x180,0x100,0xa400,0x4590,0x2233))
    for die,mask,val in product(dies,(0,0x20,0x40,0x80,0xc0,0xd7,0xff,0x140,0x180),(0,0xfeedfeed)):
        ack,enable,events=compare("irq",die,mask,val)
        bit=64 if die in (7,8) else 128
        check(ack==0x1102|(mask&bit) and enable==bit+16 and bool(events)==bool(mask&bit),"SWGEN")
    for die,v,rc in product(dies,(0,0xffffffff,0x2755),(0,0x11,0xffffffff)):
        status,events=compare("route",die,v,rc)
        check(rc==status and len(events)==(6 if die in (7,8) else 0),"post-registration")
    for board in boards:
        compare("initial_queue",board)
        compare("alloc",board)
        for size,kind,n in ((28,0,0),(28,0,1),(28,0,2),(24,0,0),(28,2,1)):
            compare("head",board,pack("<BBBBBB",3,size,5,8,kind,n)+bytes(range(22)))
        for rc in (0,0x13):
            compare("queues",board,bytes(pattern),rc)
    for off,vals in ((0,[1,0x41802]),(4,[0,0x100]),(14,[1]),(22,[0,2,0x200]),
                     (8,[0,1,0x7f00,0x7f04,0x8000,0x8180,0xff00,0xff04,0x10000]),
                     (12,[0,2,4,5,0x4000,0x4004]),(16,[4,0x3e80,0x3e84,0x4100,0x4102,0xfe80,0x10000]),
                     (20,[0,3,4,0x8000,0x8004]),(24,[0,0xffff,0x10000])):
        for v,die in product(vals,(7,8)):
            data=pattern[:]
            n=2 if off in (4,12,14,20,22) else 4
            data[off:off+n]=v.to_bytes(n,"little")
            compare("queues",(die,0),bytes(data),0)
    for board,unload,i,prior,small in product(((0,0),(2,0),(7,0),(7,1),(7,2),(7,5),(8,0)),(False,True),(0,1),(0,1,2),(0,1,2)):
        if not unload and prior==small and small!=2:continue # invalid prior allocation
        compare("stateview",board,unload,i,prior,small)
    return tally
