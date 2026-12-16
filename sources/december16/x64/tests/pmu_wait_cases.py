"""The emulated deadline, sequence and listener callbacks record exact order."""
from falcon import Machine,U,check
from itertools import product
class Wait(Machine):
    def __init__(self,pe,moved,late):
        super().__init__(pe,moved,late)
        a=self.wide
        self.pmu,self.clk,self.view,self.engine,self.tm,self.message,self.rec,self.client,self.arg=[self.mem+off for off in (0x6000,0x8000,0x9000,0xa000,0xc000,0xc200,0xd000,0xe000,0xf000)]
        self.put(self.g+(0x1e20 if a else 0x160c),self.clk)
        self.put(self.g+(0x1e38 if a else 0x1618),self.view)
        self.h(0x53b60 if a else 0x46c070,self.engine_of,2)
        self.h(0x1db130 if a else 0x5b67f0,self.service,2)
        self.h(0x1830e0 if a else 0x56b3a0,self.global_poll,4 if a else 5)
        self.h(0x478c0 if a else 0x461470,lambda:self.events.append("yield"),0)
        self.h(0x616c0 if a else 0x477860,lambda x,y:self.events.append("diagnostic"),2)
        self.h(0x396880 if a else 0x72c1d0,self.parse,3 if a else 1)
        self.h(0x1dda60 if a else 0x5b8a30,self.end_event,4)
        self.put(self.g+(0x2c0 if a else 0x160),self.stub(self.deadline,2))
        self.put(self.pmu+(0x358 if a else 0x1b0),self.stub(self.query,4))
        self.put(self.engine+(0x1680 if a else 0xb44),self.stub(self.subpoll,2))
        self.put(self.g+(0x600 if a else 0x300),self.stub(self.notify,2))
        self.put(self.g+(0x608 if a else 0x304),self.stub(self.another,2))
        self.put(self.rec+(16 if a else 12),self.stub(self.listener,5))
        self.put(self.rec+(24 if a else 16),self.arg)
        self.put(self.client+(16 if a else 8),self.stub(self.consumer,4))
        self.put(self.client+(24 if a else 12),self.stub(self.consumer,4))
    def engine_of(self,g,v):
        check((g,v)==(self.g,self.view),"display owner")
        return self.engine
    def query(self,g,p,h,v):
        check((g,p,h&U)==(self.g,self.pmu,0x1111),"query arguments")
        self.edits+=1
        check(self.edits<=9,"excess sequence polls")
        result,state=self.transitions[min(self.edits-1,len(self.transitions)-1)]
        self.events.append(("query",result,state))
        self.d(v,state)
        return result
    def subpoll(self,g,e):
        check(g==self.g and e==self.engine,"service engine")
        self.events.append("group")
    def global_poll(self,g,clk,mask,*rest):
        check((g,clk)==(self.g,self.clk),"service source")
        check(all((x&U)==0 for x in rest),"global argument")
        self.events.append(("global",mask&U))
    def service(self,g,p):
        check((g,p)==(self.g,self.pmu),"PMU poll context")
        self.events.append("service")
        return 0x14892
    def deadline(self,g,t):
        check((g,t)==(self.g,self.tm),"native deadline pointer")
        self.events.append("deadline")
        return self.expired
    def wait(self,die,group,query,expired):
        self.setlate(die)
        self.edits=0
        self.transitions=query
        self.expired=expired
        self.byte(self.pmu+(0x840 if self.wide else 0x42c),group)
        rc=self.call(0x398690 if self.wide else 0x72da80,self.g,self.pmu,0x1111,self.tm)
        return rc&U,list(self.events)
    def parse(self,g,*rest):
        check(g==self.g,"parse owner")
        self.events.append("parse")
        return self.status
    def end_event(self,g,p,m,h):
        check((g,p,m,h&U)==(self.g,self.pmu,self.message,0x1111),"init tail")
        self.events.append("end")
        return self.tail
    def notify(self,g,n):
        check(g==self.g and n&U==0,"notify arguments")
        self.events.append("notify")
        return 0x12
    def another(self,g,n):
        check(g==self.g and n&U==0,"alternate notify arguments")
        self.events.append("alternate")
    def listener(self,g,m,p,k,h):
        check((g,m,p,k&U,h&U)==(self.g,self.message,self.arg,0x32,0x1111),"listener args")
        self.events.append("listener")
    def consumer(self,g,c,m,h):
        check((g,c,m,h&U)==(self.g,self.client,self.message,0x1111),"client args")
        self.events.append("client")
    def event(self,die,typ,n,status,tail):
        a=self.wide
        self.setlate(die)
        self.status=status
        self.tail=tail
        self.w(self.message,bytes([typ,48])+bytes(46))
        self.d(self.rec,0x32);self.d(self.rec+4,typ)
        self.put(self.pmu+(0x9d8 if a else 0x5bc),self.rec)
        self.d(self.pmu+(0xe58 if a else 0x8a0),n)
        for j in range(n):self.put(self.pmu+(0xe60 if a else 0x8a4)+j*self.p.ptr,self.client)
        rc=self.call(0x3987b0 if a else 0x72db70,self.g,self.pmu,self.message,0x1111)
        return rc&U,list(self.events)
def verify(old,new,moved,meta):
    pair=[Wait(pe,moved,int(meta["dpu"]["provider"],16)) for pe in (old,new)]
    count={}
    def compare(fn,*args):
        x,y=[getattr(t,fn)(*args) for t in pair]
        check(x==y,(fn,args,x,y))
        count[fn]=count.get(fn,0)+1
        return y
    for die,group,expired,steps in product((0,2,7,8),(0,1),(0,0x65,3),
        (((0,2),),((0,0),),((0x51,1),),((0,1),(0,2)),((0,1),(0x12,1)),
         ((0,1),(0,1),(0,2)),((0,1),(0,1),(0x17,2)),
         ((0,1),(0,1),(0,1),(0,2)),((0,1),(0,1),(0,0)))):
        compare("wait",die,group,steps,expired)
    for die,typ,n,status,tail in product((0,2,7,8),(7,15),(0,1,3),(0,0x40),(0,3)):
        rc,events=compare("event",die,typ,n,status,tail)
        if typ==7 and status==0:
            check(events.count("notify")==1,"exact INIT count")
            check((events.index("notify")<events.index("listener"))==(die in (7,8)),"event order")
    return count
