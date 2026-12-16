"""December 16 AMD64 RHDF insertion sort. Preserve the candidate, probe and cookie."""
from pathlib import Path
import sys,struct,random,json
sys.path.insert(0,str(Path(__file__).resolve().parent/'src'))
from images import PE,check,digest
from pebuild import checksum
def patch(src):
 p=PE(src)
 check(p.sha=="9b82f2be586cbebd0e7b58331719240ffb3cc9fafb60c3451dd30c05179d2c53","December 14 Control Panel")
 b=bytearray(src)
 delta=0x9d700
 def edit(r,v):
  o=p.off(r,len(v));b[o:o+len(v)]=v
 def reduce(a,v):
  assert p.num(a)==v
  edit(a,struct.pack('<I',v-delta))
 for lo,hi,other in [(0x5a23c,0x5a29b,'41 3b 84 24'),(0x5a2ca,0x5a325,'41 3b 86'),(0x5a337,0x5a39c,'41 3b 85')]:
  code=bytes.fromhex('4d 8b fd 49 81 ed 18 3b 01 00') if lo==0x5a337 else b''
  code+=bytes.fromhex('8b 85 90 01 00 00 '+other+' a0 00 00 00 0f 92 c0')
  edit(lo,code.ljust(hi-lo,b'\x90'))
 # RBP stays 256 bytes above RSP. Original candidate and cookie keep their
 # distances from the entry stack pointer. Saved RBX remains in home space.
 assert p.num(0x5a1e6,'<i')==-0xb1320
 edit(0x5a1e6,struct.pack('<i',-0xb1320+delta))
 for a,v in [(0x5a1eb,0xb1420),(0x5a204,0xb1310),(0x5a22d,0x9d7f0),(0x5a3ab,0x9d7f0),
             (0x5a3bf,0x9d840),(0x5a3ce,0x9d8b0),(0x5a3d9,0x9d8b0),(0x5a3e1,0x9d8b0),
             (0x5a3eb,0x9d840),(0x5a40b,0xb1310),(0x5a41b,0xb1468),(0x5a422,0xb1420)]:reduce(a,v)
 u=0x44b374
 assert [(a,e) for a,e,x in struct.iter_unpack('<III',p.raw(*p.dirs[3])) if x==u]==[(0x5a1c4,0x5a432)]
 assert p.raw(u,40).hex()=='19440d00333568140b00331120140b001ef01ce01ad018c016701560145000007cf0320010140b00'
 for a,v in [(6,0xb1468),(12,0xb1420),(36,0xb1410)]:reduce(u+a,v)
 pos=p.num(60)+88
 edit(pos,struct.pack('<I',checksum(b,pos)))
 return bytes(b)
if __name__=='__main__':
 Path('fixed.dll').write_bytes(patch(Path('panel/nvcpl.dll').read_bytes()))
