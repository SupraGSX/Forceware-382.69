"""Execute both DDR4 implementations with deterministic memory and a simulated script.
Only native callbacks at the hardware boundary are replaced. No real MMIO.
"""
from itertools import product
from struct import pack
import unicorn as uc
from unicorn import x86_const as r
from images import check
from dp_cases import Local

U=0xffffffff

class DDR(Local):
    def __init__(self,pe,moved):
        super().__init__(pe,moved)
        a=self.wide
        self.g,self.f,self.ctx,self.script,self.row=[self.mem+j for j in (0,0x4000,0x9000,0xb000,0xc000)]
        self.events=[]
        self.rpc=self.mem+0x16000
        for j,(obj,field,handler,n) in enumerate((
            (self.g,0x3b8 if a else 0x1dc,self.read,4),
            (self.f,0xcb0 if a else 0x65c,self.mapreg,5),
            (self.f,0x9e0 if a else 0x4f4,self.secondary,6))):
            entry=self.rpc+0x20*j
            self.w(entry,b"\xcc")
            self.put(obj+field,entry)
            self.h(entry-self.base,handler,n)
        self.h(0x12d4a0 if a else 0x5218a0,self.write,3)
        self.h(0x12d410 if a else 0x5217a0,lambda s,t:self.pause("delay",s,t),2)
        self.h(0x12d3f0 if a else 0x521780,lambda s,t:self.pause("wait",s,t),2)
        self.h(0x615d0 if a else 0x4777b0,lambda x,y:self.events.append(("report",x,y&U)),2)
        self.h(0x423820 if a else 0x7a0340,self.lookup,3)
        self.h(0x134a10 if a else 0x5279e0,self.post,5)
        self.put(self.script+pe.ptr,self.g)
        self.until=0
        # The clock terminator is also the calibration entry point. This
        # explicit stop is needed when the emulator reuses a translated block.
        pc=self.base+(0x2e8933 if a else 0x698beb)
        def boundary(u,where,size,data):
            if self.until==where:u.emu_stop()
        self.u.hook_add(uc.UC_HOOK_CODE,boundary,begin=pc,end=pc)
    def step(self,begin,end):
        self.until=self.base+end
        super().step(begin,end)
        self.until=0
    def h(self,where,method,n):
        if self.wide:return self.hook(where,method,n)
        def invoke(u,at,size,arg):
            sp=self.rr(self.sp)
            value=method(*(self.i(sp+j*4+4) for j in range(n)))
            self.rw(self.sp,sp+4+n*4)
            self.rw(self.ax,value or 0)
            self.rw(self.ip,self.ptr(sp))
        self.u.hook_add(uc.UC_HOOK_CODE,invoke,begin=self.base+where,end=self.base+where)
    def put(self,where,x):self.w(where,pack(self.p.fm,x))
    def config(self,die=8,arch=0x130,memory=12,owned=True):
        self.events=[]
        self.d(self.g+(0xcac if self.wide else 0x710),die)
        self.d(self.g+(0xcb0 if self.wide else 0x714),arch)
        self.put(self.g+(0x1e28 if self.wide else 0x1610),self.f if owned else 0)
        self.d(self.f+(0x140c if self.wide else 0xca4),memory)
    def read(self,g,x,y,z):
        check((g,x&U,y&U)==(self.g,0,0),"read args")
        self.events.append(("read",z&U))
        return (z^0x4d7e5c8d)&U
    def mapreg(self,g,f,x,y,z):
        check((g,f,x&U,y&U)==(self.g,self.f,0,0),"mapper args")
        self.events.append(("map",z&U))
        return 0x450000+(z&U)
    def write(self,s,where,val):
        check(s==self.script,"script pointer")
        self.events.append(("write",where&U,val&U))
    def pause(self,kind,s,t):
        check(s==self.script,"pause pointer")
        self.events.append((kind,t&U))
    def secondary(self,g,f,a,s,val,flag):
        check((g,f,s,a)==(self.g,self.f,self.script,self.g),"clock script owner")
        self.events.append(("secondary",val&U,flag&0xff))
    def lookup(self,f,row,index):
        check((f,row&U)==(self.f,9),"timing row")
        self.events.append(("lookup",index&U))
        return self.row if self.found else 0
    def post(self,g,f,ctx,which,last):
        check((g,f,ctx,which&U,last&U)==(self.g,self.f,self.ctx,9,17),"timing args")
        self.d(ctx+0x180,0xeb1f66bc)
        self.events.append(("post",self.error))
        return self.error
    def timing(self,board,byte,cap,part,mode):
        self.config(*board)
        a=self.wide
        self.found=mode!=0
        self.error=5 if mode==2 else 0
        groups,default,requested=part
        pos=self.f+(0x3468 if a else 0x2b48)
        self.d(pos,groups)
        self.d(pos+4,default)
        self.d(self.ctx+0x1b8,requested)
        self.d(self.ctx+0x180,0x139955dd)
        self.w(self.row+0x41,bytes([byte&15,byte>>4]))
        self.w(self.f+(0x1410 if a else 0xca8),pack("<Q",cap))
        rc=self.call(0x273b30 if a else 0x635f40,self.g,self.f,self.ctx,9,17)
        # The reference speculatively fetches the same ROM row twice on
        # successful DDR4 paths. AMD64 saves the first result in a local.
        seen=[ev[1] for ev in self.events if ev[0]=="lookup"]
        check(set(seen)=={default if groups==1 or requested>=groups else requested},"partition")
        return (rc&U,self.i(self.ctx+0x180),[ev for ev in self.events if ev[0]=="post"])
    def decode(self,board,bits):
        self.config(*board)
        a=self.wide
        self.d(self.row+0x14,0x53260008|((bits>>3)&1))
        self.w(self.row+0x45,b"\x7f")
        if a:
            self.frame(rbx=self.row,r14=self.g,rcx=bits)
            self.step(0x34cc40,0x34cc53)
        else:
            sp=self.frame(ebp=self.row,eax=bits)
            self.d(sp+0x64,self.g)
            self.step(0x6ecc05,0x6ecc18)
        return self.i(self.row+0x14),self.r(self.row+0x45,1)[0]
    def clocks(self,board,flags,available,enabled):
        self.config(*board)
        a=self.wide
        self.d(self.ctx+0x260,flags)
        self.d(self.ctx+0x2a8,0x4eb209ca)
        self.d(self.ctx+0x2b4,0x5cd11b6e)
        self.w(self.f+(0xea1 if a else 0x779),bytes([available]))
        self.w(self.f+(0xeaf if a else 0x787),bytes([enabled]))
        if a:
            self.frame(rdi=self.f,rsi=self.g,rbp=self.script,r12=self.ctx,r14=0)
            self.step(0x2e888e,0x2e8933)
        else:
            self.frame(ebp=self.f,esi=self.g,edi=self.script,ebx=self.ctx)
            self.step(0x698b66,0x698beb)
        return self.events
    def calibration(self,board,periodic,active,pwrd):
        self.config(*board)
        self.d(self.ctx+0x264,0xf101c011|(periodic<<2))
        if self.wide:
            sp=self.frame(rdi=self.f,rsi=self.g,rbp=self.script,r12=self.ctx,r14=0)
            variable=sp+0x160
            self.d(sp+0x54,active)
            self.d(sp+0xcc,0x5d77362a)
            start,end=0x2e8933,0x2e89ee
        else:
            sp=self.frame(ebp=self.f,esi=self.g,edi=self.script,ebx=self.ctx)
            variable=sp+0x18
            self.d(sp+0x24,self.ctx)
            self.d(sp+0x28,active)
            start,end=0x698beb,0x698c7b
        self.d(variable,pwrd)
        self.step(start,end)
        return self.i(variable),self.events
    def barrel(self,board,training,part,mark):
        self.config(*board)
        self.d(self.ctx+0x288,0x71939c65)
        self.d(self.f+(0x3468 if self.wide else 0x2b48),part)
        if self.wide:
            sp=self.frame(rsi=self.f,r12=self.g,r13=self.script,rdi=self.ctx,rbp=training,r14=mark)
            self.q(sp+0x38,0x716ccaaedf)
            self.step(0x2838f2,0x2838fa)
            check(self.rr(r.UC_X86_REG_R14)==0x716ccaaedf,"restored R14")
        else:
            sp=self.frame(esi=self.f,ebp=self.g,ebx=self.script,edi=self.ctx)
            self.d(sp+0x14,training)
            self.d(sp+0x24,mark)
            self.step(0x644330,0x644335)
        check(bool(self.rr(r.UC_X86_REG_EFLAGS)&64)==(not mark),"barrel native continuation")
        return self.events
def verify(old,new,moved):
    x,y=DDR(old,moved),DDR(new,moved)
    counts={}
    def compare(which,*args):
        l=getattr(x,which)(*args)
        h=getattr(y,which)(*args)
        check(l==h,(which,args,l,h))
        counts[which]=counts.get(which,0)+1
        return h
    boards=[(8,0x130,12),(7,0x130,12),(2,0x130,12),(8,0x120,12),(8,0x130,8)]
    for dev in boards:
        for b in (range(256) if dev==boards[0] else (0,15,64,127,128,255)):
            decoded=compare("decode",dev,b)
            check(decoded[0]&4==(4 if dev==boards[0] and b&128 else 0),"periodic flag")
        for b,flags in product((0,0x15,0x7f,0x80,0xff),(0,1<<21,1<<53,(1<<53)|(1<<21))):
            for part,mode in (((1,2,0),1),((4,2,1),1),((4,2,6),1),((4,2,1),0),((4,2,1),2)):
                result=compare("timing",dev,b,flags,part,mode)
                if mode==1:
                    expected=(0xeb1f6680|(b&127)) if dev==boards[0] and flags&(1<<53) else 0xeb1f66bc
                    check(result[1]==expected,("VREF",dev,flags,result))
        for flags,on,q in product((0x520ab,0x10000000,0x20000000,0xf531ffac),(0,1),(0,1)):
            compare("clocks",dev,flags,on,q)
        for enabled,periodic,power in product((0,1),(0,1),(0,0x011222ff,0xffffffff)):
            if enabled and dev!=boards[0]:continue
            compare("calibration",dev,periodic,enabled,power)
        for train,groups,mark in product((0,0x80000,0x98200000,0xffffffff),(0,1,2),(0,1)):
            events=compare("barrel",dev,train,groups,mark)
            expected=8 if dev==boards[0] and groups==1 and not (train&0x80000) else 0
            check(sum(ev[0]=="write" for ev in events)==expected,"barrel writes")
    stale=(8,0x130,12,False)
    compare("decode",stale,0xff)
    compare("clocks",stale,0x10000000,1,0)
    compare("barrel",stale,0,1,0)
    return counts
