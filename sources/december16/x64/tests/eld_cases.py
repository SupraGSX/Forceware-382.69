"""Run stock AMD64 ELD construction plus the November validation and recovery paths."""
from itertools import product
from struct import pack, unpack_from
from dp_cases import Local, MASK
from images import check

class Eld(Local):
    def __init__(self,p,moved):
        super().__init__(p,moved)
        self.handle=self.mem+0x5900
        self.q(self.mem+8,self.handle)
        self.d(self.mem+0x114,0xabc5)
        self.d(self.mem+0x68,0x130)
        self.hooks=[]
        self.import_call(0x85b490,0,self.io,7)
        self.import_call(0x85b4b0,1,self.alloc,3)
        self.import_call(0x85b4a0,2,self.free,1)
        self.hook(0x4e8f0,lambda a:1,1)
        self.hook(0x4ee80,lambda *a:0,2)
        self.hook(0x3e860,lambda *a:0,2)
        self.hook(0x7dcc40,self.fill,3)
        self.hook(0x7dc8f0,self.copy,3)
    def fill(self,dst,val,n):
        self.w(dst,bytes([val&255])*n)
        return dst
    def copy(self,dst,src,n):
        self.w(dst,self.r(src,n))
        return dst
    def alloc(self,flags,n,tag):
        check((flags,n,tag)==(0,(120,12,52,16,120,256)[self.idx],0x2020564e),"ELD storage")
        self.idx+=1
        if self.problem==self.idx:return 0
        a=self.mem+0x6000+self.idx*0x200
        self.w(a-16,b"\x5f"*(n+32))
        self.live[a]=n
        return a
    def free(self,a):
        n=self.live.pop(a)
        check(self.r(a-16,16)+self.r(a+n,16)==b"\x5f"*32,"ELD allocation bounds")
    def io(self,handle,code,src,n,out,size,returned):
        check(handle==self.handle and returned>0xffffffff,"ELD native pointers")
        self.d(returned,0)
        if code==0x232ee0:
            check(n==16 and self.i(src+4)==size and self.ptr(src+8)==out,"ELD request")
            command=self.i(src)
            if command==0x782e:
                check(size==120 and self.i(out+0x74)==MASK and self.i(out)==11,"ELD lookup")
                self.d(out+4,int(self.problem=="parsed"))
                self.w(out+8,b"\x03\x40")
                if self.problem!="empty":self.w(out+0x1a,b"\x09\x07\x07")
            else:
                check(command==0x7829 and self.i(out)==17 and size==108,"ELD source")
                self.w(out,bytes(108))
                self.d(out+4,int(self.problem=="status"))
                if self.problem!="empty":self.d(out+20,0x820e4001)
                self.d(out+84,3)
            return int(self.problem==command)
        if code==0x233070:
            check(n==4 and self.i(src)==MASK and size==256,"ELD raw")
            return int(self.problem==code)
        check(code==0x232fd4 and n==120 and not out and not size,"ELD submission")
        self.posts.append(self.r(src,120))
        return int(self.problem==code)
    def request(self,flags,problem):
        self.idx=0
        self.posts=[]
        self.live={}
        self.problem=problem
        rv=self.call(0x53e00,self.mem,MASK,self.mem+0x3000,flags)
        check(not self.live and self.idx==6,("ELD allocation balance",flags,problem,self.live))
        failed=isinstance(problem,int)
        check(rv==int(failed),("ELD status",rv,problem))
        if failed and problem<=6:
            check(not self.posts,"no ELD before allocation")
            return
        check(len(self.posts)==1+int(problem==0x232fd4),("ELD attempts",problem,len(self.posts)))
        packet=self.posts[-1]
        check(unpack_from("<II",packet)==(0xabc5,MASK),"ELD owner")
        intent=unpack_from("<I",packet,112)[0]
        check(intent&5==flags&5,"ELD presence/enable")
        if failed:
            check(packet[8:112]==bytes(104) and packet[116:]==bytes(4) and intent==flags&5,"ELD clear")
        elif flags&2:
            bad=problem in ("empty","parsed") or (problem=="status" and flags==7)
            check(bool(intent&2)!=bad,("ELD valid bit",flags,problem,intent,packet[:32]))
            if bad:check(packet[8:112]==bytes(104),"ELD payload cleared")
    def edge(self,flags,status,skip,length,sads):
        buf=self.mem+0xa000
        parsed=self.mem+0xb000
        sp=self.frame(rbx=buf,r15=self.mem,r12=parsed,r14=skip,rbp=0)
        self.d(parsed+4,0)
        for k,x in ((0x148,flags&1),(0x68,flags>>1&1),(0x50,flags>>2&1),(0x74,status)):
            self.d(sp+k,x)
        self.w(buf,b"\x37"*120)
        self.d(buf+8,length)
        self.d(buf+0x70,flags|0x88)
        self.w(buf+17,bytes([sads<<4]))
        before=self.r(buf,120)
        self.step(0x54681,0x546a6)
        clear=bool(flags&2) and (length>96 or not sads or (flags==7 and status and not skip))
        if clear:
            check(self.r(buf+8,104)==bytes(104) and self.i(buf+112)==(flags&~2)|0x88,"ELD edge clearing")
        else:check(self.r(buf,120)==before,"ELD preserve")
        check([self.rr(i) for i in self.regs]==[self.handle,0x232fd4,buf,120] and self.ptr(sp+48)==sp+64,"ELD rejoin")

def check_eld(p,moved):
    c=Eld(p,moved)
    n=0
    for flags in range(16):
        problems=[None,*range(1,7),0x782e,0x233070,0x232fd4,"parsed","empty","status"]
        if not flags&2 or flags==7:problems.append(0x7829)
        for problem in problems:
            c.request(flags,problem)
            n+=1
    c=Eld(p,moved)
    c.stop_at([0x546a6])
    m=0
    for row in product(range(8),[0,1],[0,1],[0,96,97,0xffffffff],[0,1,15]):
        c.edge(*row)
        m+=1
    return dict(eld_requests=n,eld_edges=m)
