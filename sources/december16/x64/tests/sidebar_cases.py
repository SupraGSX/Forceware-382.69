"""Run the actual two page servers with a stub COM client, native child and allocator."""
from struct import pack
from itertools import product
import unicorn as uc
from unicorn import x86_const as reg
from dp_cases import Local
from images import check

class Page(Local):
    def __init__(self,p,meta,moved):
        super().__init__(p,moved)
        self.alt=self.base+(int(meta["sidebar"]["table"],16) if self.wide else 0x8c3284)
        self.original=self.base+(0x316f88 if self.wide else 0x24cd8c)
        self.avail=0x37c if self.wide else 0x2e4
        self.obj=self.mem+0x3000
        self.dev=self.mem+0x5000
        self.page=self.mem+0x6000
        self.out=self.mem+0x9000
        self.other=self.mem+0xb000
        self.rpc=self.mem+0x11000
        self.titles=(8,24,32) if self.wide else (4,16,20)
        self.sizes=(48,28) if self.wide else (28,12)
        self.factory=self.ptr(self.base+(0x433248 if self.wide else 0x2e1e8c))-self.base
        self.info=self.ptr(self.alt+6*p.ptr)-self.base
        check(self.info==self.ptr(self.original+6*p.ptr)-self.base,"both page callbacks")
        for i in range(-1,18):
            check(self.ptr(self.alt+i*p.ptr)==self.ptr(self.original+i*p.ptr),"vtable clone")
        self.h(0x876e8 if self.wide else 0x5c331,self.populate,2)
        self.h(0x87c4c if self.wide else 0x5c6a9,self.create,3)
        self.h(0x12dcd4 if self.wide else 0xd621f,self.query,5,False)
        self.h(0x7f7c4 if self.wide else 0x569c3,self.native,1,False)
        self.h(self.ptr(self.original)-self.base,self.identify,3)
        self.h(self.ptr(self.original+2*p.ptr)-self.base,self.drop,1)
        self.h(self.rpc-self.base,self.alloc,1)
        self.h(self.rpc+32-self.base,self.free,1)
        self.put(self.base+(0x310ee0 if self.wide else 0x249760),self.rpc)
        self.put(self.base+(0x310ef0 if self.wide else 0x249768),self.rpc+32)
        self.cases=[]
    def put(self,x,v):self.w(x,pack(self.p.fm,v))
    def h(self,addr,method,n,callee=True):
        if self.wide:return self.hook(addr,method,n)
        def invoke(u,at,size,unused):
            sp=self.rr(self.sp)
            rc=method(*[self.ptr(sp+4+4*i) for i in range(n)])
            self.rw(self.ax,rc or 0)
            self.rw(self.sp,sp+4+(4*n if callee else 0))
            self.rw(self.ip,self.ptr(sp))
        self.u.hook_add(uc.UC_HOOK_CODE,invoke,begin=self.base+addr,end=self.base+addr)
    def populate(self,owner,page):
        check(owner==self.obj and page==self.page,"page identity")
        if self.hr>=0:
            for i,a in enumerate(self.titles):
                self.put(self.page+a,self.other+256*i)
        return self.hr
    def create(self,outer,iid,out):
        check(not outer and out==self.out and iid==self.dev,"factory arguments")
        self.put(out,self.obj if self.hr>=0 else 0)
        return self.hr
    def identify(self,owner,iid,out):
        check(owner==self.obj and self.r(iid,16)==bytes.fromhex("00000000 00000000 c0000000 00000046"),"IUnknown")
        self.events.append("QueryInterface")
        if self.qi==0:self.put(out,self.obj)
        return self.qi
    def drop(self,owner):
        check(owner==self.obj,"release owner")
        self.events.append("Release")
    def query(self,x,dev,what,buf,size):
        check(x==0 and dev==self.dev and what==2 and size==20 and self.r(buf,20)==bytes(20),"digital query")
        check(0<=self.index<=3,"invalid display index")
        self.d(buf+4+4*self.index,self.flags)
        self.events.append("query")
        return self.failure
    def native(self,dev):
        check(dev in (0,self.dev),"native descriptor")
        self.events.append("native")
        return 0x55
    def alloc(self,n):
        check(n in (46,32),"page text length")
        self.events.append(("alloc",n))
        self.allocs+=1
        if self.allocs==self.skip:return 0
        return self.other+0x400+128*self.allocs
    def free(self,ptr):
        check(ptr in [self.other+i*256 for i in range(3)],"foreign release")
        self.events.append(("free",ptr-self.other))
    def titles_test(self):
        for alt,available,self.hr,self.skip in product((False,True),(0,1),(-2,0,1),(0,1,2)):
            self.put(self.obj,self.alt if alt else self.original)
            self.w(self.obj+self.avail,bytes([available]))
            size=self.sizes[0]
            self.w(self.page-8,b"\x19"*(size+16))
            self.events=[]
            self.allocs=0
            rc=self.call(self.info,self.obj,self.page)&0xffffffff
            values=[]
            for i,offset in enumerate(self.titles):
                a=self.ptr(self.page+offset)
                if self.hr<0:values.append("untouched")
                elif not a:values.append("empty")
                elif a==self.other+i*256:values.append("kept")
                else:
                    name=("Adjust overscan" if alt else "Adjust desktop scaling")+"\0"
                    check(self.r(a,len(name)*2)==name.encode("utf-16le"),"COM string")
                    values.append(name)
            check(self.r(self.page-8,8)+self.r(self.page+size,8)==b"\x19"*16,"page extent")
            self.cases.append((rc,values,self.events))
    def factories(self):
        for agg,self.hr,self.qi in product((0,1),(-1,0,1),(0,-3)):
            self.put(self.obj,self.original)
            self.put(self.out,self.other)
            self.events=[]
            rc=self.call(self.factory,agg,self.dev,self.out)&0xffffffff
            changed=self.ptr(self.obj)==self.alt
            check(changed==(not agg and self.hr>=0 and not self.qi),"marked identity")
            self.cases.append((rc,changed,self.ptr(self.out)==self.obj,self.events))
    def routes(self):
        for alt,available,self.index,self.flags,self.failure in product((False,True),(0,1),(0,1,2,3,4,0xffffffff),
                (0,0x40,0x80,0xc0,0x10,0x50,0x90,0x20,0xf0),(0,1)):
            self.put(self.obj,self.alt if alt else self.original)
            self.w(self.obj+self.avail,bytes([available]))
            self.d(self.dev+4,self.index)
            self.events=[]
            if self.wide:
                call=[0x7fb2a,0x7fba6,0x7fc14,0x7fca6,0x7fd56,0x8544c][len(self.cases)%6]
                stub=call+5+self.p.num(call+1,"<i")
                self.rw(reg.UC_X86_REG_RDI,self.obj if call!=0x8544c else 0)
                self.rw(reg.UC_X86_REG_RBX,self.obj if call==0x8544c else 0)
                result=self.call(stub,self.dev)
            else:
                self.rw(reg.UC_X86_REG_ESI,self.obj)
                self.prepare(self.dev)
                check(self.run(0x8c30a0)==self.end and self.rr(self.sp)==self.top+4,"cdecl page route")
                result=self.rr(self.ax)
            self.cases.append((result,self.events))
            self.events=[]
            if self.wide:rc=self.call(0x89278,self.obj,self.dev)
            else:rc=self.call(0x5d571,self.dev)
            self.cases.append((rc&0xffffffff,self.events))
    def all(self):
        self.titles_test()
        self.factories()
        self.routes()
        return self.cases
def compare(ref,native,meta,moved):
    a=Page(ref,meta,moved).all()
    b=Page(native,meta,moved).all()
    check(len(a)==len(b),"sidebar case inventory")
    for j,(x,y) in enumerate(zip(a,b)):check(x==y,("page comparison",j,x,y))
    return dict(factory=12,com_strings=36,selection=432,visibility=432,rebase=moved)
