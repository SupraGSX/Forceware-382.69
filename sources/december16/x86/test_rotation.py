"""Execute the x86 Windows rotation allocator and mode gate. Mock only the OS/RM boundary and legacy scratch memory. Tests do not submit GPU work."""
import argparse, json, struct, functools
from pathlib import Path
from patch_rotation import patch,BASE,LEGACY,NEW,u,require,digest
from unicorn import Uc,UC_ARCH_X86,UC_MODE_32,UC_HOOK_CODE
from unicorn.x86_const import *

def pack(*args):return struct.pack('<'+'I'*len(args),*args)
def relocate(src,base):
    b=bytearray(src)
    opt=u(b,60)+24
    at=u(b,opt+136);end=at+u(b,opt+140)
    while at<end:
        page,sz=struct.unpack_from('<II',b,at)
        for e, in struct.iter_unpack('<H',b[at+8:at+sz]):
            if e>>12==0:continue
            assert e>>12==3
            x=page+(e&4095)
            b[x:x+4]=pack((u(b,x)+base-BASE)&0xffffffff)
        at+=sz
    return bytes(b)
class Run:
    def __init__(self,b,base):
        self.base=base
        self.delta=base-BASE
        self.mem=relocate(b,base)
        self.uc=uc=Uc(UC_ARCH_X86,UC_MODE_32)
        uc.mem_map(base,0x350000)
        uc.mem_write(base,self.mem)
        uc.mem_map(0x1100000,0x100000)
        for func in [0x24dd24,0x24dd60,0x140f0,0x52bbf,0x52d5e,0x53c10,0x52b70]:
            uc.hook_add(UC_HOOK_CODE,self.hook,begin=func+self.delta,end=func+self.delta)
    def r(self,a):return int.from_bytes(self.uc.mem_read(a,4),'little')
    def w(self,a,*v):self.uc.mem_write(a,pack(*v))
    def hook(self,uc,ip,size,ctx):
        a=ip-self.delta;sp=uc.reg_read(UC_X86_REG_ESP);r=self.r
        def ret(value,size):
            uc.reg_write(UC_X86_REG_EAX,value)
            uc.reg_write(UC_X86_REG_ESP,sp+4+size)
            uc.reg_write(UC_X86_REG_EIP,r(sp))
        if a==0x52bbf:
            self.returns.append(uc.reg_read(UC_X86_REG_EDI))
        elif a==0x52b70:self.probes+=1
        elif a==0x52d5e:self.next_step=True;uc.emu_stop()
        elif a==0x53c10:self.cleanup+=1
        elif a==0x24dd60:self.waits+=1;ret(0,8)
        elif a==0x140f0:
            assert r(sp+4)==self.p and r(sp+8)==self.p+0xaa0
            self.scratch+=1
            # legacy allocation failure has no effect on the Pascal class lookup
            ret(0,48)
        elif a==0x24dd24:
            device,op,inp,n,out,m,bytes_returned=struct.unpack('<7I',uc.mem_read(sp+4,28))
            assert device==0x55 and n==4 and out==r(inp)
            assert r(out)==0x1357 and r(out+4)==0x2468
            if op==0x80152000:
                assert m==0x20 and r(out+8)==0x88097000 and r(out+16)==0
                cls=r(out+12)
                assert cls in self.classes
                self.requests.append(cls)
                self.w(out+24,0x22 if len(self.requests)<=self.failures else 0)
            elif op==0x80362000:
                assert m==0x20 and r(out+8)==0x906f0101 and r(out+24)==16
                reply=r(out+16)
                assert r(reply)==0x88097000
                self.w(reply+4,0xabc)
                self.w(out+28,0);self.queries+=1
            elif op==0x80002000:
                assert m==0x10 and r(out+8)==0x88097000
                self.frees+=1;self.w(out+12,0)
            else:raise AssertionError(hex(op))
            self.w(bytes_returned,m);ret(0,28)
        else:raise AssertionError(hex(a))
    def run(self,classes,angle=2,fail=0,resource=True,channel=True,existing=0,direct=False,prealloc=False,release=False):
        self.classes=classes; self.requests=[];self.returns=[];self.failures=fail
        self.scratch=self.probes=self.waits=self.cleanup=self.queries=self.frees=0
        self.next_step=False
        uc=self.uc
        p=self.p=0x1101000
        stack=0x11fe000
        stop=0x1100100
        uc.mem_write(0x1100000,bytes(0x10000))
        self.w(p+8,0x55);self.w(p+0x70,0x1357);self.w(p+0x200,angle)
        self.w(p+0xa4,p+0x2000);self.w(p+0x2004,0x2468 if channel else 0)
        self.w(p+0xa14,len(classes),p+0x3000);self.w(p+0x3000,*classes)
        self.w(p+0xa2c,existing)
        self.w(p+0xb2c,0x111)
        self.w(p+0xbc4,0x53c10+self.delta)
        self.w(p+0xab0,p+0x4000 if resource else 0)
        if prealloc:self.w(p+0xaa0,0x230)
        self.w(p-4,0x12345678);self.w(p+0xbf0,0x87654321)
        def execute(start,option):
            self.w(stack,stop,p,option,0xaabbccdd)
            regs=[UC_X86_REG_EBX,UC_X86_REG_ESI,UC_X86_REG_EDI,UC_X86_REG_EBP]
            for i,k in enumerate(regs):uc.reg_write(k,0x55500000+i)
            uc.reg_write(UC_X86_REG_ESP,stack)
            uc.emu_start(start+self.delta,stop,count=80000)
            assert self.r(p-4)==0x12345678 and self.r(p+0xbf0)==0x87654321 and self.r(stack+12)==0xaabbccdd
            if uc.reg_read(UC_X86_REG_EIP)==0x52d5e+self.delta:
                assert self.next_step and uc.reg_read(UC_X86_REG_ESP)==stack-0xc8
                return 'continue'
            assert uc.reg_read(UC_X86_REG_EIP)==stop and uc.reg_read(UC_X86_REG_ESP)==stack+12
            for i,k in enumerate(regs):assert uc.reg_read(k)==0x55500000+i
            return uc.reg_read(UC_X86_REG_EAX)
        result=execute(0x52ce0,int(direct))
        reg=self.r(p+0xa2c); token=self.r(p+0xa44)
        hooks=tuple(self.r(p+k)-self.delta if self.r(p+k) else 0 for k in [0xbcc,0xbd0])
        if release:
            assert execute(0x53c10,1)==1
            assert self.r(p+0xa2c)==0 and self.r(p+0xa44)==0 and self.frees==1
        return dict(result=result,selected=reg,token=token,methods=hooks,attempts=self.probes,requests=self.requests,returns=self.returns,cleanup=self.cleanup,queries=self.queries,waits=self.waits,legacy_alloc=self.scratch,frees=self.frees)

def test(before,after,classes):
    count=0
    for base in [BASE,0x31000000,0xbd000000]:
        orig=Run(before,base);fixed=Run(after,base)
        for angle in (0,1,2,3):
            a=orig.run(classes,angle);b=fixed.run(classes,angle)
            if angle==0:
                assert a==b and b['attempts']==0
            else:
                assert a['result']==0 and a['attempts']==3 and a['cleanup']==1 and a['requests']==[] and a['returns']==[0]*3
                assert b['result']=='continue' and b['selected']==0xc197 and b['requests']==[0xc197] and b['queries']==1 and b['token']==0xabc
                assert b['methods']==(0x54b80,0x55470) and not b['legacy_alloc']
            if base==BASE and angle==2:print('November 9',a);print('December 16',b)
            count+=1
        for opts in (dict(channel=False),dict(resource=False),dict(existing=0xc197),dict(existing=0x9097),dict(angle=0)):
            assert orig.run(classes,**opts)==fixed.run(classes,**opts)
            count+=1
        for x in (*LEGACY,0xc097,0xa297,0x9197,0,0x7777):
            for opts in (dict(direct=True,prealloc=True),dict(fail=100),dict(direct=True,prealloc=True,fail=1)):
                a=orig.run([x],**opts);b=fixed.run([x],**opts)
                assert a==b,(hex(x),opts,a,b)
                if x in LEGACY and opts.get('direct'):assert b['selected']==x
                count+=1
        for opts in (dict(),dict(angle=0),dict(direct=True)):
            assert orig.run([],**opts)==fixed.run([],**opts)
            count+=1
        assert fixed.run(classes,fail=50)['result']==0
        assert fixed.run(classes,fail=50)['requests']==[0xc197]*9
        assert fixed.run(classes,fail=2)['requests']==[0xc197]*3
        assert fixed.run(classes,fail=3)['attempts']==2
        assert fixed.run(classes,direct=True,release=True)['result']==0xc197
        assert fixed.run([0xb197,0xc197],fail=3)['selected']==0xb197
        count+=5
    print(count,'native instruction cases passed at 3 image bases. No hardware, shader or scanout qualification implied.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('original', type=Path)
    parser.add_argument('release', type=Path)
    a = parser.parse_args()
    original = a.original.read_bytes()
    target = a.release.read_bytes()
    assert __debug__ and digest(target) == 'd473a4dac65309467ff9f458f35ebabdce956149858934a0c53fa74cc3ff22f4'
    info = Path(__file__).resolve().parents[1] / 'x64/evidence/rotation-classes.json'
    sample = json.loads(info.read_text())['class_query']
    classes = [int(x,16) for x in sample['values']]
    assert len(classes) == sample['count'] and set(NEW).intersection(classes) == {0xc197}
    patch(original)  # Check the original DLL and class table.
    test(original, target, classes)
