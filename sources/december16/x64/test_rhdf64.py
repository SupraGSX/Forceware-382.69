from rhdf64 import *
from unicorn import *
from unicorn.x86_const import *
N=0x13b18
data=0x2000000
top=0x4000000
def records(keys,seed):
 r=random.Random(seed)
 b=bytearray(r.randbytes(len(keys)*N))
 for i,key in enumerate(keys):
  a=i*N
  struct.pack_into('<Q',b,a+0x50,1+i%8)
  struct.pack_into('<I',b,a+0xa0,key)
  for j in range(8):struct.pack_into('<Q',b,a+0xc0+j*0x2758,j%3)
 return bytes(b)
def machine(blob,base,limit):
 p=PE(blob);u=Uc(UC_ARCH_X86,UC_MODE_64)
 u.mem_map(base,(p.size+4095)&~4095);u.mem_write(base,p.image(base))
 u.mem_map(data-4096,0x300000)
 u.mem_map(top-limit,limit)
 u.reg_write(UC_X86_REG_GS_BASE,data-4096)
 u.mem_write(data-4096+16,struct.pack('<Q',top-4096))
 def run(b):
  sp=top-0x208
  u.mem_write(sp,struct.pack('<Q',data-2048));u.mem_write(data-8,b'12345678'+b+b'abcdefgh')
  u.reg_write(UC_X86_REG_RSP,sp);u.reg_write(UC_X86_REG_RCX,data);u.reg_write(UC_X86_REG_RDX,data+len(b));u.reg_write(UC_X86_REG_R8,0)
  regs=[UC_X86_REG_RBX,UC_X86_REG_RSI,UC_X86_REG_RDI,UC_X86_REG_RBP,UC_X86_REG_R12,UC_X86_REG_R13,UC_X86_REG_R14,UC_X86_REG_R15]
  for i,k in enumerate(regs):u.reg_write(k,0xabcd+i)
  u.emu_start(base+0x5a1c4,data-2048,count=120000000)
  assert u.reg_read(UC_X86_REG_RIP)==data-2048 and u.reg_read(UC_X86_REG_RSP)==sp+8
  assert all(u.reg_read(k)==0xabcd+i for i,k in enumerate(regs))
  assert u.mem_read(data-8,8)==b'12345678' and u.mem_read(data+len(b),8)==b'abcdefgh'
  return bytes(u.mem_read(data,len(b)))
 return u,run
def test(src,dst):
 assert __debug__ and patch(src)==dst
 for base in [0x180000000,0x789000000]:
  u,small=machine(src,base,0x40000)
  try:small(records([2,1],1))
  except UcError as e:
   assert e.errno==UC_ERR_WRITE_UNMAPPED and u.reg_read(UC_X86_REG_RIP)==base+0x32fe27
  else:raise AssertionError('expected probe limit')
  a,old=machine(src,base,0x180000);b,new=machine(dst,base,0x40000)
  rng=random.Random(42)
  sets=[[],[1],[2,1],[0xffffffff,0,0x80000000,0x7fffffff],[4,1,2,3,1],list(range(8,0,-1))]
  sets += [[rng.randrange(7) for i in range(2+j%8)] for j in range(28)]
  sets += [list(range(32))[::-1], [3]*32, [9,0,9,2,0,1]]
  for i,keys in enumerate(sets):
   raw=records(keys,i)
   try:x=old(raw);y=new(raw)
   except Exception:
    print(hex(a.reg_read(UC_X86_REG_RIP)-base),hex(b.reg_read(UC_X86_REG_RIP)-base));raise
   assert x==y and [struct.unpack_from('<I',y,j*N+0xa0)[0] for j in range(len(keys))]==sorted(keys),i
  print(hex(base),len(sets),'native comparisons passed')
if __name__=='__main__':test(*(Path(f).read_bytes() for f in sys.argv[1:]))
