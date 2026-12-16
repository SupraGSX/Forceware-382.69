"""Compare actual 11-9 and AMD64 monitor/audio paths with synthetic RM replies."""
from itertools import product
from struct import pack,unpack
import unicorn as uc
from unicorn import x86_const as r
from images import check
from edid import base_edid,fix
from link_cases import cdecl
from dp_cases import Local,MASK

def block(tag,data):
    data=bytes(data)
    check(len(data)<32,"CTA data block")
    return bytes([tag*32+len(data)])+data

def cta(*blocks,basic=False):
    stream=b"".join(blocks)
    check(len(stream)<=123,"extension size")
    d=bytearray(128)
    d[:4]=bytes([2,3,4+len(stream),64 if basic else 0])
    d[4:4+len(stream)]=stream
    return fix(d)

def screen(*blocks):
    return base_edid(len(blocks))+b"".join(blocks)

def hdmi(rate=119):
    return block(3,[3,12,0,0x12,0,0,rate])

def forum(rate=119,flags=136):
    return block(3,[0xd8,0x5d,0xc4,1,rate,flags,0])

def vectors():
    speaker=block(4,[3,0,0])
    pcm=block(1,[9,127,7,15,7,1,0x15,7,0x1c])
    audio=cta(pcm,speaker,basic=True)
    unrelated=block(3,[0x12,0x34,0x55,0,1,2,3,4,5,6])
    rows=[screen(),screen(cta()),screen(cta(basic=True)),screen(audio),screen(cta(),audio),
          screen(cta(),cta(),cta(),cta(),audio),screen(*([cta()]*14+[audio])),
          screen(cta(hdmi(),forum())),screen(cta(forum(),hdmi())),screen(cta(hdmi(),unrelated)),
          screen(cta(unrelated,hdmi())),screen(cta(forum(),unrelated)),screen(cta(hdmi(),pcm,speaker),cta(forum())),
          screen(cta(hdmi(),hdmi(60),pcm)),screen(cta(block(1,[0xff,0,0]))),
          screen(cta(block(1,[0xf,7,1,0x15,7]))),screen(cta(block(3,[3,12,0]))),
          screen(cta(block(3,[3,12]))),screen(cta(block(3,[0xd8,0x5d,0xc4,2,1,2,3]))),
          screen(cta(block(2,[16,17,18,97]),block(7,[0,1]),block(7,[5,3,4]),hdmi(),pcm))]
    for n in (1,7,14,15,16):
        rows.append(screen(cta(*(block(1,[9,i+1,1]) for i in range(n)))))
    bad=bytearray(screen(audio))
    bad[252]^=1
    rows.append(bytes(bad))
    return rows

class Screen(Local):
    def __init__(self,p,moved,meta):
        super().__init__(p,moved)
        self.syms=({k:int(v,16) for k,v in meta["c"]["audio"]["exports"].items()} if self.wide else
            dict(audioGate=0xdb8b90,parsedAudio=0xdb8b3c,refreshSummary=0xdb8fbd,audioSource=0xdb8c65,sinkAudio=0xdb9240,readCaps=0xdb89fc,parseEdid=0xdb855c))
        self.rec=self.mem+0x4000
        self.scratch=self.mem+0xa000
        self.out=self.mem+0x10000
        self.inp=self.mem+0x12100
        self.allocated=False
        self.calls=[]
        self.d(self.rec,MASK)
        self.d(self.rec+0x2cf8,2)
        self.d(self.rec+0x2cfc,1)
        self.d(self.rec+0x2ce0,32)
        self.d(self.mem+(0x15b0 if self.wide else 0x1388),0xbeef)
        self.d(self.mem+(0xc38 if self.wide else 0xac0),0x1122)
        self.d(self.mem+(0xc64 if self.wide else 0xaec),0x3344)
        self.w(self.inp,pack("<II",0x11,MASK))
        self.budget=9000
        self.hm=True
        self.limit=60000
        self.source=16500
        self.selected=594000
        for x,y,method,n in [(0x4546bc,0x37fd8,self.allocate,3),(0x4546b6,0x37fd2,self.release,1),(0x431be0,0x10c60,self.lookup,2),
               (0x435d90,0x15490,self.control,5),(0x45daf0,0x433f0,self.legacy,4)]:
            self.std(x,y,method,n)
    def run(self,rva,stop=None):
        self.u.emu_start(self.base+rva,self.end if stop is None else self.base+stop,count=400000)
        return self.rr(self.ip)
    def std(self,x,y,method,n):
        if self.wide:return self.hook(y,method,n)
        def fake(u,addr,size,unused):
            sp=self.rr(self.sp)
            ret=self.i(sp)
            value=method(*unpack("<"+"I"*n,self.r(sp+4,n*4)))
            self.rw(self.ax,value or 0)
            self.rw(self.sp,sp+4*n+4)
            self.rw(self.ip,ret)
        self.u.hook_add(uc.UC_HOOK_CODE,fake,begin=self.base+x,end=self.base+x)
    def config(self,data,error=""):
        self.data=data
        self.error=error
        self.calls=[]
        self.w(self.rec+0x30,data[:512].ljust(512,b"\0"))
        self.d(self.rec+0x2c,min(len(data),512))
        if error=="mismatch":self.w(self.rec+0x47,b"\xa7")
        self.w(self.scratch-16,b"\x7f"*2080)
        self.w(self.out-16,b"\xa5"*576)
    def allocate(self,kind,n,tag):
        check((kind,n,tag)==(0,2048,0x4144564e) and not self.allocated,"snapshot allocation")
        self.calls.append("alloc")
        self.allocated=self.error!="alloc"
        return self.scratch if self.allocated else 0
    def release(self,address):
        check(self.allocated and address==self.scratch,"pool balance")
        check(self.r(address-16,16)+self.r(address+2048,16)==b"\x7f"*32,"scratch bounds")
        self.allocated=False
        self.calls.append("free")
    def lookup(self,owner,mask):
        check((owner,mask)==(self.mem,MASK),"adapter lookup")
        return self.rec
    def legacy(self,adapter,kind,data,n):
        check(kind==0x151 and n==8 and self.i(data)==MASK,"board clock query")
        self.calls.append('legacy')
        self.d(data+4,self.source)
        return int(self.error=="legacy")
    def control(self,a,b,cmd,q,n):
        n&=0xffffffff
        check((a,b,self.i(q),self.i(q+4))==(0x1122,0x3344,0xbeef,MASK),"request owner")
        self.calls.append(cmd)
        if cmd==0x730241:
            check(n==24 and self.allocated and unpack("<QII",self.r(q+8,16))==(self.scratch,2048,0),"EDID request pointer or extent")
            if self.error=="read":return 0
            self.w(self.scratch,self.data)
            self.d(q+16,{"overflow":2049,"short":127}.get(self.error,len(self.data)))
        elif cmd==0x731148:
            check(n==12,"audio packet")
            self.d(q+8,self.budget)
            if self.error=="budget":return 0
        elif cmd==0x730293:
            check(n==12,"HDMI SET")
            self.calls.append(self.i(q+8))
            if self.error=="set":return 0
        elif cmd==0x73028a:
            check(n==20,"HDMI GET")
            self.d(q+8,self.selected)
            if self.error=="get":return 0
        else:raise ValueError(hex(cmd))
        return 1
    def project(self,name):
        obj=self.rec
        args,n={
             "parsedAudio":((self.mem,obj+0x30,self.i(obj+0x2c),self.out),107),
             "refreshSummary":((self.mem,obj+0x30,self.i(obj+0x2c),self.out),107),
             "audioGate":((self.mem,0x782e,8,self.inp,4,self.out),4),
             "audioSource":((self.mem,self.out,obj,14850,2200),84),
             "sinkAudio":((self.mem,obj),0)}[name]
        site=self.syms[name]
        if name=="audioGate":
            site=0x1c070 if self.wide else 0x43b920
        if self.wide and name in ("parsedAudio","refreshSummary","audioSource"):
            begin={"parsedAudio":0x1d021,"refreshSummary":0x27d53,"audioSource":0x11393}[name]
            check(self.p.raw(begin,1)==b"\xe8","entry opcode")
            site=begin+5+self.p.num(begin+1,"<i")
            if name!="audioSource":
                self.rw(r.UC_X86_REG_RSI if name=="parsedAudio" else r.UC_X86_REG_R15,self.mem)
                args=args[1:]
        rc=self.call(site,*args)
        check(self.r(self.out-16,16)+self.r(self.out+n,16)==b"\xa5"*32 and not self.allocated,"audio output bounds")
        return rc,self.r(self.out,n),self.calls

def summaries(ref,native):
    def clear(a,value,n):
        check(a==native.out and n==107 and not value,"native summary")
        native.w(a,bytes(n))
        return a
    native.hook(0x38340,clear,3)
    def clear32(u,addr,size,user):
        sp=ref.rr(ref.sp)
        ret,a,v,n=unpack("<IIII",ref.r(sp,16))
        check(a==ref.out and not v and n==107,"32-bit summary")
        ref.w(a,bytes(n))
        ref.rw(ref.sp,sp+4)
        ref.rw(ref.ax,a)
        ref.rw(ref.ip,ret)
    at=ref.base+0x454040
    ref.u.hook_add(uc.UC_HOOK_CODE,clear32,begin=at,end=at)
    rows=vectors()
    for i in range(32):
        payload=([3,12,0]+[63]*28)[:i]
        for other in [hdmi(),forum(),block(3,[5,6,7,8])]:
            rows.extend([screen(cta(other,block(3,payload))),screen(cta(block(3,payload),other))])
    for i,data in enumerate(rows):
        results=[]
        for c in (ref,native):
            c.config(data)
            c.w(c.scratch,data)
            rc=c.call(0x50ebe0 if c.wide else 0x864150,c.scratch,len(data),c.out)
            check(c.r(c.out-16,16)+c.r(c.out+107,16)==b"\xa5"*32,"summary guard")
            results.append((rc,c.r(c.out,107)))
        check(results[0]==results[1],("native vendor",i,[str(rc)+":"+s.hex() for rc,s in results]))
    return len(rows)

def compare(x,y,moved,meta):
    ref=Screen(x,moved,None)
    native=Screen(y,moved,meta)
    total=0
    rows=vectors()
    for j,data in enumerate(rows):
        for error in (["","alloc","read","short","overflow","mismatch","budget"] if j in (0,3,5,6,12,14) else [""]):
            for what in ("parsedAudio","refreshSummary","audioGate","sinkAudio","audioSource"):
                for budget in ((0,1,3,9000) if what=="audioSource" and not error else (9000,)):
                    for c in (ref,native):c.config(data,error);c.budget=budget
                    a,b=ref.project(what),native.project(what)
                    check(a==b,("audio mismatch",j,error,what,budget,a,b))
                    total+=1
    for data in rows:
        native.config(data)
        before=native.project("sinkAudio")[0]
        native.frame(r15=native.rec,rsi=native.mem,rbx=native.inp)
        native.d(native.inp+0x2c,0x8020)
        native.step(0x1ce5f,0x1ce73)
        check(native.i(native.inp+0x2c)==0x8020|(int(bool(before))<<8),"presence bit")
    return dict(descriptions=len(rows),audio_projections=total,presence=len(rows),native_summaries=summaries(ref,native))
