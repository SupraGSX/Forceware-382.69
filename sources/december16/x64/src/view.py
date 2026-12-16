"""Inspect a pinned PE image by relative virtual address."""
import sys,re
from pathlib import Path
from images import PE
from capstone import Cs,CS_ARCH_X86,CS_MODE_64,CS_MODE_32
from struct import iter_unpack
def functions(p):
 return list(iter_unpack("<III", p.raw(*p.dirs[3]))) if p.dirs[3][1] else []
def cuts(p,x,s):
 return next(((a,b) for a,b,_ in functions(p) if a<=x<b), (x,x+s))
def dis(p,x,n):
 code=Cs(CS_ARCH_X86,CS_MODE_64 if p.ptr==8 else CS_MODE_32)
 for i in code.disasm(p.raw(x,n),x):
  print('%08x %-22s %-8s %s'%(i.address,i.bytes.hex(),i.mnemonic,i.op_str))
def rip(p,x):
 for _,r,n,off,_,flags in p.sections:
  if not flags&0x20000000:continue
  data=p.b[off:off+n]
  for m in re.finditer(rb'[\x8d\x8b\x89\x39\x3b\x03\x0b\x2b\x33\xff][\x05\x0d\x15\x1d\x25\x2d\x35\x3d]|[\xe8\xe9]',data):
   loc=r+m.end()
   if loc+4<r+n and loc+4+p.num(loc,"<i")==x:yield r+m.start()
if __name__=='__main__':
 p=PE(Path(sys.argv[1]).read_bytes())
 for part in sys.argv[2:]:
  ref,_,size=part.partition(':')
  if ref.startswith('@'):
   x=int(ref[1:],16)
   print(hex(x),[hex(q) for q in rip(p,x)])
   continue
  x=int(ref,16)
  a,b=cuts(p,x,0xa0) if not size else (x,x+int(size,16))
  dis(p,a,b-a)
