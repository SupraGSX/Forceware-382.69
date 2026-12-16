"""Test the translated call sites with a simulated native PMU queue."""
from struct import pack
from falcon import Machine,U,check

class Calls(Machine):
    def __init__(self,pe,moved,meta):
        super().__init__(pe,moved,int(meta["dpu"]["provider"],16))
        a=self.wide
        self.pmu,self.cmd,self.reply,self.desc,self.data,self.timer,self.hdl,self.priv,self.heap,self.ack=[self.mem+k for k in (0x6000,0x8000,0x8100,0x8200,0x8400,0x9a00,0x9c00,0xa000,0xb000,0xd000)]
        self.put(self.g+(0x1ef0 if a else 0x1674),self.pmu)
        if a:
            self.h(0x37fd8,self.alloc,3)
            self.h(0x37fd2,self.free,1)
        else:
            self.put(self.base+0x88b8d8,self.stub(self.alloc,3))
            self.put(self.base+0x88b8d4,self.stub(self.free,1))
        self.notify=self.stub(self.delivery,5)
        self.send=self.stub(self.native,10)
        self.sync=self.stub(self.synchronous,10)
        self.put(self.pmu+(0x340 if a else 0x1a4),self.send)
        self.put(self.pmu+(0x348 if a else 0x1a8),self.sync)
        self.live=False
        self.fm="<QIIII" if a else "<IIII"
        self.half=24 if a else 16
        self.size=self.p.ptr
    def alloc(self,kind,n,tag):
        check((kind&U)==0 and 32<=n<=4096 and not self.live,("pool",kind,n,self.live))
        self.events.append(("pool",tag&U))
        if self.fail:return 0
        self.live=True
        self.length=n
        self.w(self.heap,b"\x88"*(n+16))
        return self.heap
    def free(self,ptr):
        check(self.live and ptr==self.heap and self.r(self.heap+self.length,16)==b"\x88"*16,"pool release")
        self.live=False
        self.events.append("free")
    def delivery(self,g,reply,arg,handle,status):
        check((g,handle&U)==(self.g,0x15745),"completion identity")
        self.events.append(("reply",self.r(reply,self.r(reply+1,1)[0]),arg==self.priv,status&U))
    def region(self,x,off,n,extra=0):
        return pack(self.fm,x,off,n,extra,*([0] if self.wide else []))
    def init(self,die,fault=0,fw=0,error=0):
        self.setlate(die)
        self.fault=fault
        self.fw=fw
        self.error=error
        self.fail=fault==1
        self.pending=None
        self.d(self.hdl,0x15745)
        self.w(self.cmd,bytes(256))
        self.w(self.reply,bytes(256))
        self.w(self.desc,bytes(self.half*2))
        self.w(self.data,bytes(range(256))*4)
        self.w(self.ack,bytes(64))
    def descriptor(self,c,r,d):
        x=self.ptr(d)
        n=self.i(d+self.size+4)
        check(12<=n<=512,("rpc size",n))
        for a in (d,d+self.half):
            check(self.r(a,self.size+12)==self.region(x,4,n)[:self.size+12],"copyback extent")
        check(self.r(r,48)==b"\0\x30"+bytes(46),"reply extent")
        self.events.append(("send",self.r(c,28),self.r(x,n)))
        return x
    def respond(self,x,reply):
        unit=self.r(x,1)[0]
        self.w(reply,bytes((0 if self.fault==2 else unit,3 if self.fault==3 else 49 if self.fault==4 else 8)))
        self.byte(x+3,self.fw)
        if self.fault in (5,6,7):self.byte(x+self.fault-5,0xef)
    def native(self,g,p,c,r,d,q,callback,ctx,seq,t):
        return self.submit(False,g,p,c,r,d,q,callback,ctx,seq,t)
    def synchronous(self,g,p,c,r,d,q,callback,ctx,seq,t):
        return self.submit(True,g,p,c,r,d,q,callback,ctx,seq,t)
    def submit(self,sync,g,p,c,r,d,q,callback,ctx,seq,t):
        check((g,p,seq,t)==(self.g,self.pmu,self.hdl,self.timer),"submit identity")
        if c==self.cmd:
            self.events.append(("native",sync,bool(r),bool(d),q&U,callback==self.notify,ctx==self.priv))
        else:
            check((q&U)==1,"PMU queue")
            x=self.descriptor(c,r,d)
            if sync:
                check(not callback and not ctx,"RPC synchronous submit")
                self.respond(x,r)
            else:
                check(self.live and callback and ctx==self.heap,"async callback")
                self.pending=(callback,ctx,x)
        return self.error
    def finish(self):
        if self.pending and not self.error:
            cb,context,x=self.pending
            check(self.live,"pending context released")
            self.respond(x,self.ack)
            self.call(cb-self.base,self.g,0 if self.fault==8 else self.ack,context,0x15745,0x46 if self.fault==9 else 0)
        check(not self.live,"leaked RPC context")
    def invoke(self,sites,params,sync=False):
        # Sites specify x64 CALL and the x86 convention up to its rejoin.
        wide,old,end,extra,reg=sites
        fn=self.sync if sync else self.send
        if self.wide:
            sp=self.frame(rcx=params[0],rdx=params[1],r8=params[2],r9=params[3],rdi=self.pmu,rsi=self.pmu,rbx=self.pmu)
            self.w(sp+32,pack("<6Q",*params[4:]))
            self.step(wide,wide+6)
            return self.readreg("eax")
        sp=self.frame(eax=fn,ecx=fn,edx=fn,esi=self.g,edi=self.pmu,ebx=self.pmu)
        self.w(sp,pack("<10I",*params))
        self.advance(old,end,40+extra)
        return self.readreg(reg)
# The emulator returns from the stub before resuming the suspended CPU.
# This keeps the real submission stack and locks in place across the callback.
class Inline(Calls):
    interrupt=None
    def interrupt_call(self,cb,*args):
        check(not self.interrupt,"nested dispatch")
        self.interrupt=cb,args
        self.u.emu_stop()
    def run(self,rva,stop=None):
        while True:
            self.u.emu_start(self.base+rva,self.end if stop is None else self.base+stop,count=3100000)
            ip=self.rr(self.ip)
            if self.interrupt is None:return ip
            cb,args=self.interrupt
            self.interrupt=None
            state=self.u.context_save()
            old=self.top
            self.top=(self.rr(self.sp)&~15)-0x408
            check(self.top>self.mem+0x1c000,"callback stack")
            self.call(cb-self.base,*args)
            self.top=old
            self.u.context_restore(state)
            rva=ip-self.base
