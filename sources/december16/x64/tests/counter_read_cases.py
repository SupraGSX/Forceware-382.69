"""Counter readback through the released x86 and native AMD64 entries."""
from itertools import product
from struct import pack
from falcon import Machine,U,check

class Reader(Machine):
    def __init__(self,pe,moved,meta):
        super().__init__(pe,moved,int(meta["dpu"]["provider"],16))
        self.pmu,self.out=self.mem+0x7000,self.mem+0x9000
        self.put(self.g+(0x2b8 if self.wide else 0x15c),self.stub(self.timer,4))
        self.put(self.pmu+(0x6c8 if self.wide else 0x368),self.stub(self.dmem,6))
        if self.wide:
            self.put(self.pmu+0x348,self.stub(self.sync,10))
        else:
            self.h(0x72b560,self.sync,10)
    def dmem(self,g,p,addr,dest,n,flag):
        check((g,p,addr&U,dest,n&U,flag&255)==(self.g,self.pmu,0x400,self.out,self.count*2,0),"stock DMEM request")
        self.events.append("dmem")
        self.w(dest,b"\x5a"*(2*self.count))
    def timer(self,g,n,at,t):
        check(g==self.g and (n&U)==(t&U)==0,"timer arguments")
        self.clock=at
        self.events.append('timer')
        self.d(at,0x7788)
    def sync(self,g,p,cmd,ack,desc,q,notes,ctx,seq,timer):
        check((g,p,q&U,notes,ctx,timer)==(self.g,self.pmu,1,0,0,self.clock),"counter submission")
        check(self.i(timer)==0x7788 and self.i(seq)==0,"submission state")
        check(self.r(cmd,28)==pack("<2I",0x1c11,0x37410280)+bytes(20),"read envelope")
        check(self.r(ack,48)==bytes((0,48))+bytes(46),"ack init")
        x=self.ptr(desc)
        row=pack("<QIIII",x,4,36,0,0) if self.wide else pack("<IIII",x,4,36,0)
        check(self.r(desc,len(row)*2)==row*2,"bidirectional data")
        check(self.r(x,36)==bytes((17,4,0,255))+bytes(32),"counter RPC")
        self.events.append("sync")
        self.d(seq,0x12345678)
        self.w(x+12,bytes(range(24)))
        self.w(x,bytes((17,4,0,self.fw)))
        self.w(ack,bytes((17,48)))
        if self.bad==1:self.byte(ack,18)
        if self.bad==2:self.byte(ack+1,3)
        if self.bad==3:self.byte(ack+1,49)
        if self.bad==4:self.byte(x,16)
        if self.bad==5:self.byte(x+1,3)
        if self.bad==6:self.byte(x+2,1)
        return self.rc
    def sample(self,die,enabled,n,bad=0,fw=0,rc=0,empty=False):
        self.setlate(die)
        a=self.wide
        self.count,self.bad,self.fw,self.rc=n,bad,fw,rc
        self.d(self.pmu+(0xafc if a else 0x690),enabled)
        self.d(self.pmu+(0xaf4 if a else 0x688),0x400)
        self.byte(self.pmu+(0xb3c if a else 0x6d0),n)
        self.w(self.out-4,b'\xf7'*528)
        result=self.call(0x4b6520 if a else 0x81a380,self.g,self.pmu,0 if empty else self.out)&U
        changed=0 if result else 2*n
        out=(bytes(range(24)) if die in (7,8) else b'\x5a'*510)[:changed]
        check(self.r(self.out-4,528)==b'\xf7'*4+out+b'\xf7'*(524-changed),("counter output",result,self.events,n))
        return result,tuple(self.events)
def verify(old,new,moved,meta):
    pair=[Reader(p,moved,meta) for p in (old,new)]
    trials=0
    def match(*args):
        nonlocal trials
        x,y=(p.sample(*args) for p in pair)
        check(x==y,(args,x,y))
        trials+=1
        return x
    for die,enabled,n in product((0,2,4,6,7,8),(0,1),(0,1,2,3,9,10,11,12,13,255)):
        status,events=match(die,enabled,n)
        late=die in (7,8)
        expected=0x55 if not enabled else 0x1f if late and n>12 else 0
        check(status==expected and events==(() if expected else ('timer','sync') if late else ('dmem',)),"counter dispatch")
    for die in (7,8):
        for fw in range(256):match(die,1,12,0,fw)
        for bad in range(1,7):check(match(die,1,1,bad)[0]==0x56,"malformed response")
        check(match(die,1,1,0,0,0x99)[0]==0x99,"caller error")
        check(match(die,1,1,0,0,0,True)[0]==0x1f,"missing output")
    return dict(cases=trials,firmware_statuses=256)
