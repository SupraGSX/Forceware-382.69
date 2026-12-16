"""Rebuild from the December 14 rotation EXE and desktop ZIP in a fresh directory."""
from rhdf64 import *
from sfx import sha,inventory,extract,check_seal
from pebuild import timestamp
import os,datetime,subprocess,zipfile
day=datetime.date(2026,12,16)
epoch=timestamp(day)
name="Forceware 382.69 x64 (12-16-2026)"
def date(b):
 return b.replace(b'12-14-2026',b'12-16-2026').replace(b'12/14/2026',b'12/16/2026').replace(b'2026-12-14',b'2026-12-16')
def wrap(src,tree,dst,entry):
 b=src.read_bytes()
 a,op,conf=check_seal(b,False,entry)
 for p in [*tree.rglob('*'),tree]:os.utime(p,(epoch,epoch))
 z=Path(tree.name+'.7z').resolve()
 assert not z.exists()
 subprocess.run(['7z','a','-t7z','-m0=lzma2','-mx=5','-md=32m','-mmt=2','-mtc=off','-mta=off','-mtr=off',str(z),'.'],cwd=tree,stdout=subprocess.DEVNULL,check=True)
 cfg=date(conf.encode())
 if entry=='Forceware.exe':assert cfg.count(name.encode())==3
 out=bytearray(b[:a]+cfg+z.read_bytes())
 struct.pack_into('<I',out,op-16,epoch)
 struct.pack_into('<I',out,op+64,checksum(out,op+64))
 check_seal(out,False,entry)
 dst.write_bytes(out)
 assert extract(dst,Path(tree.name+'-readback'))==inventory(tree)
 print(dst,sha(dst),flush=True)
def update(src):
 assert __debug__ and sha(src)=='2697d80cba81524d6e0bb3887622834f575a8ee4677714d95e89dbd68e3ca4cd'
 outer=Path('package');panel=Path('control')
 extract(src,outer)
 dd=outer/'Display.Driver'
 nested=dd/'NvCplSetupInt.exe'
 extract(nested,panel)
 dll=panel/'nvcpl.dll'
 dll.write_bytes(patch(dll.read_bytes()))
 for p in [panel/'DisplayControlPanel.nvi',outer/'README-X64.txt',outer/'setup.cfg',outer/'XPSetup.cfg',outer/'ListDevices.txt',dd/'DisplayDriver.nvi',*dd.glob('*.inf')]:
  b=p.read_bytes();assert date(b)!=b,p
  p.write_bytes(date(b))
 launcher=outer/'Forceware.exe'
 b=bytearray(launcher.read_bytes())
 old='12-14-2026'.encode('utf-16le')
 assert b.count(old)==1
 b=b.replace(old,'12-16-2026'.encode('utf-16le'))
 pos=struct.unpack_from('<I',b,60)[0]+88
 struct.pack_into('<I',b,pos,checksum(b,pos))
 launcher.write_bytes(b)
 wrap(nested,panel,nested,'setup.exe')
 contents=inventory(outer)
 assert len(contents)==634 and len(inventory(panel))==472
 (outer/'SHA256SUMS.txt').write_bytes(''.join(f'{v}  {k}\r\n' for k,v in sorted(contents.items()) if k!='SHA256SUMS.txt').encode())
 wrap(src,outer,Path(name+'.exe'),'Forceware.exe')
def desktop(disk):
 assert sha(disk)=='475fce9a511546b67b7e90c58f18c70d2fa5d0288489735c3bee260fe7ceee8a'
 root=Path('package-readback')
 with zipfile.ZipFile(disk) as z:
  meta=json.loads(z.read('package.json'));names=z.namelist()
 meta.update(date=day.isoformat(),installer=sha(Path(name+'.exe')),inf=sha(root/'Display.Driver/nv4_dispi.inf'),rhdf=True)
 for v in meta['members'].values():
  p=root/'Display.Driver'/v['file']
  if p.name=='NvCplSetupInt.exe':v.update(stored_sha256=sha(p),expanded_sha256=sha(p),size=p.stat().st_size)
  assert sha(p)==v['stored_sha256']
 def read(k):return (json.dumps(meta,indent=2,sort_keys=True)+'\n').encode() if k=='package.json' else (root/k).read_bytes()
 with zipfile.ZipFile('Have-Disk.zip','x') as z:
  for k in names:
   item=zipfile.ZipInfo(k,(2026,12,16,12,0,0));item.create_system=0;item.external_attr=32
   z.writestr(item,read(k),compress_type=zipfile.ZIP_DEFLATED,compresslevel=5)
 with zipfile.ZipFile('Have-Disk.zip') as z:
  for k in names:assert z.read(k)==read(k)
if __name__=='__main__':
 update(Path(sys.argv[1]))
 if len(sys.argv)>2:desktop(Path(sys.argv[2]))
