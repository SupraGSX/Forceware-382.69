"""PMU shared buffer lifetime on emulated 32- and 64-bit XP kernels."""
from struct import pack
from itertools import product
from falcon import Machine,check,U
from surface391 import API
SIZE=0x59718
ADDR=0x9876543212345000

class Surfaces(Machine):
    def __init__(self,pe,moved,meta):
        super().__init__(pe,moved,int(meta["dpu"]["provider"],16))
        self.pmu,self.o,self.mm,self.m,self.cpu=[self.mem+t for t in (0x6000,0x8000,0x9000,0xa000,0x20000)]
        self.u.mem_map(self.cpu,0x5a000)
        a=self.wide
        self.table=self.base+(int(meta["surface"]["slots"],16) if a else 0xefb550)
        self.stride=48 if a else 60
        self.write=self.stub(self.send,6)
        self.put(self.g+(0x1e48 if a else 0x1620),self.mm)
        self.put(self.pmu+(0x6d0 if a else 0x36c),self.write)
        self.arg=self.pmu+(0x978 if a else 0x55c)
        self.pattern=bytes(range(48))
        self.w(self.arg,self.pattern)
        for name,rva,n in (("buffer",0x72fb00,3),("describe",0x72f860,1),("bind",0x72f9f0,1),
                        ("map",0x56c5b0,3),("unmap",0x56c790,5),("unbind",0x72fad0,1),
                        ("free_description",0x72f7f0,1),("destroy_buffer",0x72f7c0,1),("rail_property",0x61cce0,2)):
            self.h(API["xp_"+name] if a else rva,getattr(self,name),n)
        if a:
            self.h(API["xp_fill"],self.fill,3)
        else:
            self.h(0xefb538,lambda g,p:self.unload_status,2)
        self.a64={k:int(v,16) for k,v in meta["c"]["surface391"]["exports"].items()}
        self.unload_status=0
    def run(self,rva,stop=None):
        self.u.emu_start(self.base+rva,self.end if stop is None else self.base+stop,count=3800000)
        return self.rr(self.ip)
    def reset(self,die,prop,enabled,fail):
        self.setlate(die)
        self.prop=prop
        self.enabled=enabled
        self.fail=fail
        self.w(self.table,bytes(self.stride*16))
        self.w(self.cpu,b"\x81"*(SIZE+8))
        self.w(self.o,bytes(0x60))
    def buffer(self,g,p,out):
        check((g,p)==(self.g,self.pmu),"PMU owner")
        self.events.append("create")
        if self.fail=="create":return 0x51
        if self.fail!="null":self.put(out,self.o)
        return 0
    def describe(self,o):
        check(o==self.o,"descriptor object")
        offset=0x18 if self.wide else 0x14
        check((self.r(o+8,8),self.i(o+offset),self.i(o+offset+4))==(pack("<Q",SIZE),2,1),"size, memory space, cache")
        self.events.append("describe")
        if self.fail=="describe":return 0x40
        self.put(o+16,self.m)
        return 0
    def bind(self,o):
        check(o==self.o,"GPU map")
        self.events.append("bind")
        if self.fail=="bind":return 0x19
        self.q(o+0x28,ADDR)
        self.byte(o+48,0x94)
        if self.fail=="partial":return 0x14
    def map(self,g,m,desc):
        check((g,m,desc)==(self.g,self.mm,self.m),"CPU map")
        self.events.append("map")
        return 0 if self.fail=="map" else self.cpu
    def fill(self,dst,b,n):
        check((dst,b&255,n)==(self.cpu,0,SIZE),"CPU surface size")
        self.w(dst,bytes(n))
        return dst
    def unmap(self,g,m,desc,out,v):
        check((g,m,desc,self.ptr(out),v&U)==(self.g,self.mm,self.m,self.cpu,1),"unmap args")
        self.events.append("unmap")
        self.put(out,0)
    def unbind(self,o):
        check(o==self.o,"unbinding")
        self.events.append("unbind")
        if self.fail=="unbind":return 0x54
        self.q(o+40,0)
    def free_description(self,o):
        check(o==self.o,"free buffer descriptor")
        self.events.append("free")
        if self.fail=="free":return 0x55
        self.put(o+16,0)
    def destroy_buffer(self,out):
        check(self.ptr(out)==self.o,"release PMU object")
        self.events.append("destroy")
        if self.fail=="destroy":return 0x56
        self.put(out,0)
    def rail_property(self,g,dst):
        check(g==self.g,"GPU property owner")
        self.events.append("property")
        self.byte(dst,self.enabled)
        return self.prop
    def send(self,g,p,off,src,n,port):
        check((g,p)==(self.g,self.pmu),"write args")
        check((n&U) in (48,60),"payload length")
        self.events.append(("write",off&U,self.r(src,n&U),port&255))
        return 0x31 if self.fail=="write" else 0
    def argv(self,second=False):
        self.events.clear()
        if self.wide:
            sp=self.frame(rcx=self.g,rdx=self.pmu,r8=0x1fd0,r9=self.arg)
            self.d(sp+32,48);self.byte(sp+40,0)
            site=0x1dcaff if second else 0x1dca92
            self.step(site,site+6)
        else:
            sp=self.frame(eax=self.write)
            self.w(sp,pack("<6I",self.g,self.pmu,0x1fd0,self.arg,48,0))
            site=0x5b7d09 if second else 0x5b7caf
            self.stop_at((site+6,site+15)) if site+6 not in self.stops else None
            end=self.run(site)-self.base
            check(self.rr(self.sp)==sp+24 and end==site+(6 if self.rr(self.ax) else 15),"x86 forward path")
        check(self.r(self.arg,48)==self.pattern,"native PMU argv unchanged")
        return self.rr(self.ax)&U,list(self.events)
    def release(self,status=0):
        self.events.clear()
        if self.wide:
            self.frame(rsi=self.g,rbx=self.pmu,edi=status)
            self.step(0x399ae0,0x399aec)
            value=self.rr(self.ax)
        else:
            self.unload_status=status
            value=self.call(0x72eb20,self.g,self.pmu)
        return value&U,list(self.events)
    def sequence(self,die,prop,enabled,fail):
        self.reset(die,prop,enabled,fail)
        result=[self.argv()]
        if self.events[-1:] and isinstance(self.events[-1],tuple) and "map" in self.events:
            check(self.r(self.cpu,SIZE+8)==bytes(SIZE)+b"\x81"*8,"bounded zeroing")
            self.d(self.cpu,0xbada55)
            result.append(self.argv(True))
            check(self.i(self.cpu)==0xbada55,"buffer reuse")
        result.append(self.release(0x37))
        result.append(self.release())
        self.fail=None
        result.append(self.release())
        check(self.ptr(self.table)==0,"released owner")
        return result
    def leases(self):
        self.reset(7,0,1,None)
        check(self.argv()[0]==0,"surface")
        q=self.mem+0x10000
        get=self.a64["pmu_acquire391"]
        put=self.a64["pmu_release391"]
        check(self.call(get,self.g,self.pmu,q)==0 and self.ptr(q)==self.cpu,"lease")
        check(self.call(get,self.g,self.pmu,q)==0x63 and self.argv()[0]==0x63 and self.release()==(0x63,[]),"exclusion")
        self.call(put,self.g+8,self.pmu)
        check(self.release()==(0x63,[]),"wrong owner")
        self.call(put,self.g,self.pmu)
        check(self.release()[0]==0,"deferred unmap")
        check(self.call(get,self.g,self.pmu,q)==0x1f,"use after unmap")
        for i in range(16):self.put(self.table+i*self.stride,self.pmu+0x100+i*8)
        check(self.argv()[0]==0x51,"all slots in use")
        self.reset(8,0,0,None)
        self.argv()
        self.q(self.o+8,1<<24)
        check(self.argv()[0]==0xffff,"24 bit size")
        self.q(self.o+8,1<<32)
        check(self.argv()[0]==0xffff,"upper size")
        self.release()
        return 9

def verify(old,new,moved,meta):
    pair=[Surfaces(pe,moved,meta) for pe in (old,new)]
    count=0
    for die,prop,enabled,fail in product((0,2,7,8),(0,0x56,0x3a),(0,1),
                   (None,"create","null","describe","bind","partial","map","write","unbind","free","destroy")):
        args=die,prop,enabled,fail
        x,y=[s.sequence(*args) for s in pair]
        check(x==y,(args,x,y))
        if not fail and prop in (0,0x56) and die in (7,8):
            expected=bytes(range(44))+pack("<QII",ADDR,0x94059718,4 if enabled and not prop else 0)
            check(y[0][1][-1]==("write",0x1fc4,expected,0),"argv bytes")
        count+=1
    return dict(lifetimes=count,leases=pair[1].leases())
