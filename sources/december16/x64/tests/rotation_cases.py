"""Run original and updated XP x64 display instructions with simulated OS/RM calls."""
from pathlib import Path
import json,sys,struct
from unicorn import Uc,UC_ARCH_X86,UC_MODE_64,UC_HOOK_CODE
from unicorn.x86_const import *
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from rotation64 import patch,LEGACY,ORDER,PE,digest,check
P=0x2001000
CH=P+0x2000
BUF=P+0x4000
PUSH=0x2020000
SP=0x20f0008
STOP=0x2000000
ARGS=(UC_X86_REG_RCX,UC_X86_REG_RDX,UC_X86_REG_R8,UC_X86_REG_R9)
SAVED=(UC_X86_REG_RBX,UC_X86_REG_RBP,UC_X86_REG_RSI,UC_X86_REG_RDI,UC_X86_REG_R12,UC_X86_REG_R13,UC_X86_REG_R14,UC_X86_REG_R15)
class Run:
    def __init__(self,b,base):
        pe=PE(b)
        self.base=base
        self.u=u=Uc(UC_ARCH_X86,UC_MODE_64)
        u.mem_map(base,(pe.size+4095)&~4095)
        u.mem_write(base,pe.image(base))
        u.mem_map(STOP,0x100000)
        for n,rva in enumerate((0x85b490,0x85b4a0,0x85b4e8)):
            self.qw(base+rva,STOP+16+n*16)
        for ip in [STOP+16,STOP+32,STOP+48]+[base+x for x in
                   (0x588a3,0x58580,0x59c80,0x5430,0x3f630,0x5ac10)]:
            u.hook_add(UC_HOOK_CODE,self.hook,begin=ip,end=ip)
    def w(self,at,*args):self.u.mem_write(at,struct.pack('<%dI'%len(args),*args))
    def qw(self,at,x):self.u.mem_write(at,struct.pack('<Q',x))
    def r(self,at):return int.from_bytes(self.u.mem_read(at,4),'little')
    def q(self,at):return int.from_bytes(self.u.mem_read(at,8),'little')
    def hook(self,u,ip,size,ctx):
        a=ip-self.base
        sp=u.reg_read(UC_X86_REG_RSP)
        rcx,rdx,r8,r9=(u.reg_read(x) for x in ARGS)
        arg=lambda i:self.q(sp+i*8)
        def ret(x):
            u.reg_write(UC_X86_REG_RAX,x)
            u.reg_write(UC_X86_REG_RSP,sp+8)
            u.reg_write(UC_X86_REG_RIP,self.q(sp))
        if a==0x588a3:u.emu_stop()
        elif a==0x58580:self.events.append("probe")
        elif a==0x59c80:self.events.append("cleanup")
        elif ip==STOP+32:self.events.append("free cache");ret(0)
        elif ip==STOP+48:self.events.append("wait");ret(0)
        elif ip==STOP+16:
            out,m=arg(5),self.r(sp+48)
            assert rcx==0x55 and r9==8 and self.q(r8)==out
            assert self.r(out)==0x1357 and self.r(out+4)==0x2468
            obj=self.r(out+8)
            if rdx==0x80152000:
                assert m==32 and obj==0x88097000 and self.q(out+16)==0
                cls=self.r(out+12)
                assert cls in self.classes
                self.requests.append(cls)
                self.w(out+24,0x22 if len(self.requests)<=self.fail else 0)
            elif rdx==0x80362000:
                assert m==32 and obj==0x906f0101 and self.r(out+24)==16
                reply=self.q(out+16)
                assert self.r(reply)==0x88097000
                self.w(reply+4,0xabc)
                self.w(out+28,0)
                self.events.append("query")
            elif rdx==0x80002000:
                assert m==16 and obj==0x88097000
                self.events.append("free");self.w(out+12,0)
            else:raise AssertionError(hex(rdx))
            self.w(arg(7),m);ret(0)
        elif a==0x5430:
            assert rcx==P
            if rdx==P+0xc90:
                self.events.append("legacy");ret(0);return
            index=len(self.surfaces)
            assert index<2 and arg(5)==P+(0x198,0x1f0)[index] and self.r(sp+72)==8
            pitch,h=arg(7),self.r(sp+64)
            self.surfaces.append((self.r(pitch),h))
            self.w(rdx,0x200+index)
            self.qw(r8,0x4000000*(index+1))
            self.qw(arg(5),0x4000000*(index+1))
            self.w(pitch,(self.r(pitch)+255)&~255)
            ret(self.r(pitch)*h)
        elif a==0x3f630:
            assert rcx==P and self.offset<rdx<0x8000
            self.segments.append(struct.unpack('<%dI'%(rdx-self.offset),u.mem_read(PUSH+self.offset*4,(rdx-self.offset)*4)))
            self.offset=rdx
            self.w(CH+0x48,rdx);ret(rdx)
        elif a==0x5ac10:self.slots.append(rcx)
        else:raise AssertionError(hex(ip))
    def call(self,start,*args):
        u=self.u
        for k,v in zip(ARGS,args):u.reg_write(k,v)
        for i,k in enumerate(SAVED):u.reg_write(k,0x5555555500000000+i)
        self.qw(SP,STOP);self.qw(SP+40,0x1234567855443322)
        u.reg_write(UC_X86_REG_RSP,SP)
        try:u.emu_start(self.base+start,STOP,count=200000)
        except Exception:
            print("Stopped at RVA",hex(u.reg_read(UC_X86_REG_RIP)-self.base))
            raise
        assert self.r(P-4)==0x12345678 and self.r(P+0x1ffc)==0x87654321 and self.q(SP+40)==0x1234567855443322
        if u.reg_read(UC_X86_REG_RIP)==self.base+0x588a3:return 'continue'
        assert u.reg_read(UC_X86_REG_RIP)==STOP and u.reg_read(UC_X86_REG_RSP)==SP+8
        for i,k in enumerate(SAVED):assert u.reg_read(k)==0x5555555500000000+i
        return u.reg_read(UC_X86_REG_EAX)
    def run(self,classes,angle=2,fail=0,resource=True,channel=True,existing=0,direct=False,prealloc=False,release=False):
        self.classes,self.fail=classes,fail
        self.events=[];self.requests=[]
        self.u.mem_write(P-8,bytes(0x11000))
        self.w(P-4,0x12345678);self.w(P+0x1ffc,0x87654321)
        self.qw(P+8,0x55);self.w(P+0x90,0x1357);self.w(P+0x268,angle)
        self.qw(P+0xc8,CH);self.w(CH+4,0x2468 if channel else 0)
        self.w(P+0xbfc,len(classes));self.qw(P+0xc00,P+0x3000)
        if classes:self.w(P+0x3000,*classes)
        self.w(P+0xc18,existing)
        self.qw(P+0xd48,0x111)
        self.qw(P+0xe68,self.base+0x59c80)
        self.qw(P+0xca0,BUF if resource else 0)
        if prealloc:self.w(P+0xc90,0x230)
        result=self.call(0x58810,P,int(direct))
        info=(result,self.r(P+0xc18),self.r(P+0xc30),self.requests,self.events,self.q(P+0xe78),self.q(P+0xe80))
        if release:
            assert self.call(0x59c80,P,1)==1
            assert self.r(P+0xc18)==self.r(P+0xc30)==0 and self.events.count('free')==1
        return info

def test(src,final):
    check(__debug__,"tests require assertions")
    after,desc=patch(src)
    assert after==final and desc==json.loads((ROOT/'evidence/rotation64.json').read_bytes())
    sample=json.loads((ROOT/'evidence/rotation-classes.json').read_bytes())['class_query']
    classes=[int(x,16) for x in sample['values']]
    assert len(classes)==sample['count'] and set(classes)&set(ORDER)=={0xc197}
    cases=0
    for base in (0x10000,0x180000000,0x7ff802100000):
        old=Run(src,base);new=Run(final,base)
        for angle in range(4):
            a=old.run(classes,angle);b=new.run(classes,angle)
            if angle==0:assert a==b and 'probe' not in a[4]
            else:
                assert a[0:4]==(0,0,0,[]) and a[4].count('probe')==3 and 'cleanup' in a[4]
                assert b==('continue',0xc197,0xabc,[0xc197],['probe','query'],base+0x5b0b0,base+0x5bb20)
            cases+=1
        for opts in (dict(channel=False),dict(resource=False),dict(existing=0xc197),dict(existing=0x9097),dict(angle=0)):
            assert old.run(classes,**opts)==new.run(classes,**opts)
            cases+=1
        for x in (*LEGACY,0xc097,0xa297,0x9197,0,0x7777):
            for opts in (dict(direct=True,prealloc=True),dict(fail=100),dict(direct=True,prealloc=True,fail=1)):
                a=old.run([x],**opts);b=new.run([x],**opts)
                assert a==b
                if x in LEGACY and opts.get('direct'):assert b[1]==x
                cases+=1
        for opts in (dict(),dict(angle=0),dict(direct=True)):
            assert old.run([],**opts)==new.run([],**opts)
            cases+=1
        a=new.run(classes,fail=50)
        assert a[0]==0 and a[3]==[0xc197]*9 and "cleanup" in a[4]
        assert new.run(classes,fail=2)[3]==[0xc197]*3
        assert new.run(classes,fail=3)[4].count('probe')==2
        assert new.run(classes,direct=True,release=True)[0]==0xc197
        assert new.run([0xb197,0xc197],fail=3)[1]==0xb197
        assert new.run([0xb197,0xc197])[1]==0xc197
        cases+=6
    return dict(allocator_cases=cases,bases=3,sha256=digest(final))

if __name__=='__main__':
    print(json.dumps(test(*(Path(s).read_bytes() for s in sys.argv[1:])),indent=2))
