"""Build from the XP AMD64 installer envelopes and verify both 7-Zip layers."""
from pathlib import Path
from struct import unpack_from,pack_into
import os,subprocess,hashlib,zlib
from images import check
from pebuild import checksum,timestamp

def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def inventory(root):
    result={}
    for p in sorted(root.rglob("*")):
        check(not p.is_symlink(),"links in input")
        if p.is_file():result[p.relative_to(root).as_posix()]=sha(p)
    check(result and len(set(k.casefold() for k in result))==len(result),"ambiguous package paths")
    return result

def extract(src,dest):
    dest.mkdir(parents=True,exist_ok=False)
    subprocess.run(["7z","x","-y","-o"+str(dest),str(src)],stdout=subprocess.DEVNULL,check=True)
    return inventory(dest)

def check_seal(data,signed,entry="setup.exe"):
    pe=unpack_from("<I",data,60)[0]
    op=pe+24
    check(data[:2]==b"MZ" and data[pe:pe+6]==b"PE\0\0L\x01" and unpack_from("<H",data,op)[0]==0x10b,"installer front end")
    a=data.find(b";!@Install@!")
    b=data.find(b"7z\xbc\xaf\x27\x1c",a)
    check(a==897536 and 0<b-a<4096,"configuration bounds")
    check(zlib.crc32(data[b+12:b+32])==unpack_from("<I",data,b+8)[0],"7z start CRC")
    skip,n,crc=unpack_from("<QQI",data,b+12)
    end=b+32+skip+n
    check(n<16<<20 and end<=len(data) and zlib.crc32(data[end-n:end])==crc,"7z header CRC")
    cert,size=unpack_from("<II",data,op+128)
    if signed:
        check(cert and size and cert+size==len(data) and 0<=cert-end<8 and not any(data[end:cert]),"base certificate bounds")
    else:
        check(not cert and not size and end==len(data),"unexpected output overlay")
        check(unpack_from("<I",data,op+64)[0]==checksum(data,op+64),"installer checksum")
    conf=data[a:b].decode("utf8")
    check('RunProgram=".\\\\\\\\'+entry+'"' in conf,"setup entry")
    return a,op,conf

def repack(src,tree,dest,work,day,revision,outer):
    archive=(work/("outer.7z" if outer else "control.7z")).resolve()
    check(not archive.exists() and not dest.exists(),"new archive path")
    epoch=timestamp(day)
    for p in [*tree.rglob("*"),tree]:
        check(not p.is_symlink(),"installer symlink")
        os.utime(p,(epoch,epoch))
    payload=inventory(tree)
    subprocess.run(["7z","a","-t7z","-m0=lzma2","-mx=5","-md=32m","-mmt=2","-mtc=off","-mta=off","-mtr=off",str(archive),"."],cwd=tree,check=True,stdout=subprocess.DEVNULL)
    old=src.read_bytes()
    a,op,config=check_seal(old,True)
    if outer:
        title=f"Forceware 382.69 XP x64 {revision} ({day:%m-%d-%Y})"
        config=config.replace(r"DisplayDriver\\368.81\\WinXP_64\\International",title)
        config=config.replace("NVIDIA Display Driver v368.81 - International Package",title+" - Experimental")
        config=config.replace("NVIDIA Display Driver v368.81 - International",title)
        check(config.count(title)==3 and "368.81" not in config,"x64 installer labels")
    final=bytearray(old[:a]+config.encode("utf8")+archive.read_bytes())
    pack_into("<I",final,op-16,epoch)
    pack_into("<II",final,op+128,0,0)
    pack_into("<I",final,op+64,checksum(final,op+64))
    check(check_seal(final,False)[2]==config,"packaging metadata")
    with dest.open('xb') as stream:stream.write(final)
    os.utime(dest,(epoch,epoch))
    readback=work/("outer-check" if outer else "control-check")
    check(extract(dest,readback)==payload,"complete extracted inventory")
    return payload
