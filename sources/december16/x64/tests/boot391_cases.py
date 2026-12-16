"""Run both complete native Falcon write and PMU bootstrap functions."""
from itertools import product
from struct import pack
from falcon import Machine,U,check

class Boot(Machine):
    def __init__(self,pe,moved,late):
        super().__init__(pe,moved,late)
        a=self.wide
        self.pmu,self.iface,self.f,self.owner,self.hdr=[self.mem+t for t in (0x6000,0x8000,0x9000,0xa000,0xb000)]
        self.put(self.f+(0x490 if a else 0x2b0),self.owner)
        self.put(self.owner+(0x18 if a else 12),self.stub(self.reset,2))
        self.put(self.owner+(0x50 if a else 40),self.stub(self.build,5))
        self.put(self.f+(0x278 if a else 0x13c),self.stub(self.final,6))
        self.put(self.pmu+(0x308 if a else 0x188),self.iface)
        self.put(self.iface+(0xf0 if a else 0x78),self.f)
        self.put(self.f+(0xb0 if a else 0x58),self.stub(self.get,4))
        self.put(self.f+(0xd0 if a else 0x68),self.stub(self.set,4))
        self.put(self.pmu+(0x6c8 if a else 0x368),self.stub(self.read,6))
        self.put(self.pmu+(0xdf8 if a else 0x86c),self.stub(self.message,4))
        self.handler=self.pmu+(0xe28 if a else 0x884)
        for j,site in enumerate(((0x615d0,0x616c0) if a else (0x4777b0,0x477860))):
            self.h(site,lambda x,y,j=j:self.events.append(("report",j,x&U,y&U)),2)
    def reset(self,g,o):
        check((g,o)==(self.g,self.owner),"reset arguments")
        self.events.append("reset")
        return self.errors[0]
    def build(self,g,o,slot,out,n):
        check((g,o,slot)==(self.g,self.owner,self.f+(0x360 if self.wide else 0x1b8)),"descriptor arguments")
        self.original=out
        self.w(out,self.temp)
        self.d(n,self.length)
        self.events.append("build")
    def final(self,g,f,off,s,n,port):
        check((g,f,off&U,port&255)==(self.g,self.f,0,0),"Falcon destination")
        n&=U
        check(n<=84,"descriptor extent")
        check(self.r(self.original,len(self.temp))==self.temp,"original descriptor changed")
        self.events.append(("write",s==self.original,self.r(s,n)))
        return self.errors[1]
    def boot(self,die,kind,variant,errors):
        self.setlate(die)
        a=self.wide
        self.errors=errors
        dpu=kind==1
        self.length=52 if variant==1 else 56
        self.d(self.f+(0x4d0 if a else 0x2e0),kind)
        self.d(self.f+(0x3f0 if a else 0x220),(0x627000 if dpu else 0x87000)+(variant==2))
        self.put(self.f+(0x370 if a else 0x1c0),0 if variant==3 else self.hdr)
        for i,(k,v) in enumerate(((0,0x290),(8,2),(12,0x01698d1a),(0x5c,0x2800),(0x6c,0),(0x74,0),(0x78,0x1d18),(0x80,0x2914))):
            self.d(self.hdr+k,v+(i+4==variant))
        tmp=bytearray(range(56))
        for i,(k,v) in enumerate(((4,0),(24,0 if dpu else 0x3e00),(20,0x1d18 if dpu else 0x27f8),(36,0x2914 if dpu else 0x5b7c))):
            tmp[k:k+4]=pack("<I",v+(i+12==variant))
        self.temp=bytes(tmp)
        rc=self.call(0x25d060 if a else 0x623300,self.g,self.f)
        return (rc&U,list(self.events))
    def get(self,g,f,queue,dst):
        check((g,f)==(self.g,self.f),"bootstrap queue")
        self.events.append("get")
        self.d(dst,0x200)
        self.queue=queue
    def set(self,g,f,queue,v):
        check((g,f,queue)==(self.g,self.f,self.queue),"queue commit")
        self.events.append(("advance",v&U))
    def read(self,g,p,off,dst,n,port):
        off=(off&U)-0x200
        n&=U
        check((g,p,port&255)==(self.g,self.pmu,0) and 0<=off<=4 and 0<=n<=255 and off+n<=255,"read extent")
        self.events.append(("read",off,n))
        self.w(dst,self.wire[off:off+n])
        return self.errors[1 if off else 0]
    def message(self,g,p,packet,flags):
        check((g,p,flags&U)==(self.g,self.pmu,0),"init message")
        check(self.ptr(self.handler)==self.base+(0x396490 if self.wide else 0x72bc80),"event handoff")
        self.events.append(("dispatch",self.r(packet,48)))
        return self.errors[2]
    def init(self,die,unit,size,kind,status,errors):
        self.setlate(die)
        self.errors=errors
        self.put(self.handler,0)
        self.wire=bytes((unit,size,44,55,kind,status))+bytes(range(6,255))
        rc=self.call(0x399b00 if self.wide else 0x72ec20,self.g,self.pmu)
        return (rc&U,list(self.events),self.ptr(self.handler)!=0)

def verify(old,new,moved,meta):
    machines=[Boot(pe,moved,int(meta["dpu"]["provider"],16)) for pe in (old,new)]
    count={}
    def case(method,*args):
        x,y=[getattr(t,method)(*args) for t in machines]
        check(x==y,(method,args,x,y))
        count[method]=count.get(method,0)+1
        return x
    for die,kind,i,err in product([0,2,7,8],(0,1,7),range(16),((0,0),(0x19,0),(0,0x16))):
        rc,events=case("boot",die,kind,i,err)
        if not i and not any(err):
            check(len(events[-1][2])==(84 if die in (7,8) and kind in (1,7) else 56),"expected descriptor size")
    for status in range(256):
        rc,events,committed=case("init",7,7,52,0,status,(0,0,0))
        check(committed==(status==0),"firmware error reached host dispatcher")
        if not status:
            wire=machines[0].wire
            check(events[-1]==("dispatch",b"\x07\x30"+wire[2:5]+wire[6:11]+wire[12:30]+wire[32:52]),"52 to 48 layout")
    for die,size,unit,kind in product((7,8),range(256),(6,7),(0,1)):
        rc,events,changed=case("init",die,unit,size,kind,0,(0,0,0))
        check(changed==(unit==7 and size==52 and not kind),"bootstrap acceptance")
    for die,err in product((0,2,7,8),((0,0,0),(2,0,0),(0,5,0),(0,0,0x31))):
        case("init",die,7,52 if die in (7,8) else 48,0,0,err)
    return count
