"""Compare native and pool-backed AMD64 profile queries at both load addresses."""
from dp_cases import Local
from images import check
from itertools import product
from struct import pack
from unicorn import x86_const as r

class Query(Local):
    def __init__(self,p,moved,pooled):
        super().__init__(p,moved)
        self.pooled=pooled
        self.list=self.mem+0x4000
        self.obj=self.mem+0x8000
        self.pool=self.mem+0xa000
        self.out=self.mem+0x9000
        self.u.mem_map(self.mem+0x20000,0x40000)
        self.q(self.base+0x97a960,self.list)
        self.q(self.list+3*8,self.obj)
        self.q(self.list+6*8,self.obj+256)
        self.q(self.list+8*8,self.obj+512)
        self.hook(0x77f400,self.fill,3)
        self.hook(0x7cdbd0,self.build,1)
        self.hook(0x7cd860,self.details,2)
        self.hook(0x7dc8a0,self.selector,2)
        self.hook(0x7dc0a0,self.extract,3)
        self.hook(0x7cda20,self.fallback,4)
        if pooled:
            self.import_call(0x85b4b0,1,self.alloc,3)
            self.import_call(0x85b4a0,2,self.release,1)
        else:
            # Preserve RAX at the native stack probe. The synthetic stack is mapped.
            self.w(self.base+0x7dcd2a,b"\xc3")
    def alloc(self,flags,n,tag):
        check((flags,n,tag)==(1,0x1370,0x2020564e) and not self.live,"profile size")
        if self.problem=="alloc":return 0
        self.live=True
        self.nalloc+=1
        self.w(self.pool,bytes(n))
        return self.pool
    def release(self,p):
        check(self.live and p==self.pool,"profile lifetime")
        check(self.r(p-16,16)+self.r(p+0x1370,16)==b"\x75"*32,"profile bounds")
        self.live=False
    def fill(self,p,v,n):
        check(v==0 and n in (0x28,0x12d8),"profile reset")
        self.w(p,bytes(n))
        return p
    def build(self,p):
        self.events.append("construct")
        self.buf=p
        if self.pooled:
            check(self.live and p==self.pool+0x90 and self.top-self.rr(self.sp)==80,"profile stack")
        check(self.r(p,0x12d8)==bytes(0x12d8),"profile scratch")
        self.d(p,3)
        self.w(p+0xd04,pack("<3I",3,6,8))
        self.q(p+0x12c8,self.first)
        self.q(p+0x1130,self.second)
        return int(self.problem=="construction")
    def details(self,p,obj):
        check(p==self.buf and obj==self.obj,"profile constructor arguments")
        self.events.append("populate")
    def selector(self,context,out):
        idx=int(self.ptr(context)==self.buf+0x1138)
        check(self.ptr(context)==self.buf+(0x1138 if idx else 0xfa0) and self.ptr(context+16)==self.buf+4,"profile records")
        check(self.i(context+24)==3 and self.i(context+28)==0 and self.i(context+32)==1,"profile ordinal")
        self.d(out,{"range":3,"negative":-1}.get(self.problem,1 if idx else 2))
        self.events.append("second" if idx else "first")
        return self.code2 if idx else self.code1
    def extract(self,buf,n,out):
        self.events.append("extract")
        check(n==1 and self.i(out)==2 and self.i(out+4)==2,"profile extract")
        self.d(out+20,int(self.problem=="inactive"))
    def fallback(self,buf,index,out,enabled):
        check(buf==self.buf and not index,"profile last selection")
        self.events.append("fallback")
        self.d(out,9)
        self.w(enabled,b"\1")
        return int(self.problem!="none")
    def exercise(self,first,second,code2,code1,problem):
        self.first,self.second,self.code2,self.code1,self.problem=first,second,code2,code1,problem
        self.nalloc=0
        self.live=False
        self.events=[]
        self.w(self.out,b"\x57"*16)
        self.w(self.pool-16,b"\x75"*0x1390)
        self.d(self.obj+0x3f3f8,0 if problem=="disabled" else 1<<30)
        for offset in (256,512):
            self.d(self.obj+offset+0x3c,int(problem!="feature"))
            self.d(self.obj+offset+0x5c,int(problem=="excluded"))
        ret=self.call(0x7cdd80,4 if problem=="missing" else 3,self.out,self.out+4,self.out+8)&255
        check(not self.live and self.nalloc==int(self.pooled and problem not in ("disabled","missing","alloc")),"profile ownership")
        result=self.r(self.out,16)
        if not ret:check(result==b"\x57"*16,"no profile publication")
        return ret,result,self.events

def compare(stock,patched,moved):
    a=Query(stock,moved,False)
    b=Query(patched,moved,True)
    count=0
    for row in product((0,1),(0,1),(0,1,100),(0,1,100),
              ("","disabled","missing","feature","excluded","construction","none","inactive","range","negative")):
        before,after=a.exercise(*row),b.exercise(*row)
        check(before==after,("profile",row,before,after))
        count+=1
    check(b.exercise(1,1,100,100,"alloc")== (0,b"\x57"*16,[]),"pool failure")
    return dict(profile_equivalence=count,pool_denial=1)
