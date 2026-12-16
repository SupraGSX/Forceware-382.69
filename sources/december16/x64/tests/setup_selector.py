"""Exercise the exact AMD64 launcher using simulated Windows API responses."""
import json,sys
from pathlib import Path
from struct import pack,unpack
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX,
    UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RSP)
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"tests"),str(ROOT/"src")]
from xp_imports import PE,check,imports,exports,resolve

def scenario(p,full=False,sku=1,version=(5,2),sp=2,framework=0,codecs=0,
             prompt=False,yes=False,args="",failure=False):
    uc=Uc(UC_ARCH_X86,UC_MODE_64)
    base=p.base
    uc.mem_map(base,(p.size+4095)&~4095)
    uc.mem_write(base,p.image(base))
    uc.mem_map(0x100000,0x40000)
    uc.reg_write(UC_X86_REG_RSP,0x13fff8)
    def store(at,value):uc.mem_write(at,pack("<I",value))
    def wide(at,text):
        uc.mem_write(at,(text+"\0").encode("utf-16le"))
        return len(text)
    def read(at):
        buf=bytearray()
        while True:
            pair=uc.mem_read(at,2)
            if pair==b"\0\0":return buf.decode("utf-16le")
            buf.extend(pair)
            at+=2
    folder="C:\\Drivers (x64)\\Vidéο\\"
    exe=folder+"Forceware.exe"
    chosen=folder+("XPSetup.exe" if full else "setup.exe")
    wide(0x110000,'"'+exe+'"'+args)
    api={}
    for i,(mod,key,at) in enumerate(imports(p)):
        ptr=0x100000+i*16
        api[ptr]=key
        uc.mem_write(base+at,pack("<Q",ptr))
        uc.mem_write(ptr,b"\xc3")
    hits=[]
    result=[]
    def invoke(cpu,addr,size,unused):
        name=api[addr]
        hits.append(name)
        a,b,c,d,sptr=[cpu.reg_read(reg) for reg in
            (UC_X86_REG_RCX,UC_X86_REG_RDX,UC_X86_REG_R8,UC_X86_REG_R9,UC_X86_REG_RSP)]
        def arg(i):return unpack("<Q",cpu.mem_read(sptr+8*i,8))[0]
        rc=1
        if name=="GetModuleFileNameW":rc=wide(b,exe)
        elif name=="GetCommandLineW":rc=0x110000
        elif name=="GetVersionExW":
            check(cpu.mem_read(a,4)==pack("<I",284),"version structure")
            store(a+4,version[0])
            store(a+8,version[1])
            store(a+276,sp)
            cpu.mem_write(a+282,bytes([sku]))
        elif name=="RegOpenKeyExW":
            check(sku==1 and read(b).endswith("\\NDP\\v4\\Full"),"XP Full registry")
            if (d==0x201 and framework==32) or (d==0x101 and framework==64):
                cpu.mem_write(arg(5),pack("<Q",100))
                rc=0
            else:rc=2
        elif name=="RegQueryValueExW":
            check(read(b)=="Install","framework flag")
            store(d,4)
            store(arg(5),1)
            store(arg(6),4)
            rc=0
        elif name=="RegCloseKey":rc=0
        elif name=="GetSystemDirectoryW":rc=wide(a,"C:\\WINDOWS\\system32")
        elif name=="GetSystemWow64DirectoryW":rc=wide(a,"C:\\WINDOWS\\SysWOW64")
        elif name=="GetFileAttributesW":
            check(read(a).endswith("\\windowscodecs.dll"),"WIC")
            rc=32 if codecs & (1 if "SysWOW64" in read(a) else 2) else 0xffffffff
        elif name=="MessageBoxW":
            check(prompt and "GeForce Experience" in read(b) and d&0x100,"download choice")
            rc=6 if yes else 7
        elif name=="lstrlenW":rc=len(read(a))
        elif name in ("lstrcpyW","lstrcatW"):
            wide(a,("" if name=="lstrcpyW" else read(a))+read(b))
            rc=a
        elif name=="CreateProcessW":
            check(read(a)==chosen and read(b)=='"'+chosen+'"'+args,"Setup and arguments")
            check(read(arg(8))==folder and arg(5)==0,"working directory and handles")
            cpu.mem_write(arg(10),pack("<QQ",101,102))
            rc=int(not failure)
        elif name=="CloseHandle":check(a in (101,102),"child handles")
        elif name=="WaitForSingleObject":
            check(a==101 and b&0xffffffff==0xffffffff,"wait")
            rc=0
        elif name=="GetLastError":rc=2
        elif name=="GetExitCodeProcess":store(b,3010)
        elif name=="ExitProcess":
            result.append(a)
            cpu.emu_stop()
        else:raise ValueError(name)
        cpu.reg_write(UC_X86_REG_RAX,rc)
    uc.hook_add(UC_HOOK_CODE,invoke,begin=0x100000,end=0x100fff)
    uc.emu_start(base+p.num(p.num(60)+40),0,count=50000)
    check(result==[2 if failure else 3010] and hits.count("CreateProcessW")==1,"exit")
    check(hits.count("MessageBoxW")==int(prompt),"interaction")
    if sku!=1:check("RegOpenKeyExW" not in hits and "GetFileAttributesW" not in hits,"Server")
    return chosen[len(folder):]

def test(file,api64=None):
    p=PE(file.read_bytes())
    check(p.ptr==8 and not imports(p,True),"launcher type")
    if api64:
        reg={x.name.lower():exports(PE(x.read_bytes())) for x in api64.glob("*.dll")}
        for mod,key,_ in imports(p):check(resolve(reg,mod,key) is not None,key)
    cases={
      "XP clean":{}, "XP .NET32":dict(framework=32,full=True),
      "XP .NET64":dict(framework=64,full=True),
      "XP WIC yes":dict(codecs=3,prompt=True,yes=True,full=True),
      "XP WIC no":dict(codecs=3,prompt=True),
      "XP WIC WOW64 only":dict(codecs=1),"XP WIC native only":dict(codecs=2),
      "XP unattended":dict(codecs=3,args=' -s -log:"C:\\Test Logs"'),
      "XP arguments":dict(framework=32,full=True,args=' -log:"C:\\Test Logs"'),
      "Server clean":dict(sku=3), "Server .NET":dict(sku=3,framework=32,codecs=3),
      "Server WIC":dict(sku=3,codecs=3),"Domain controller":dict(sku=2,framework=64),
      "Unknown":dict(sku=0,framework=32),"XP SP1":dict(sp=1,framework=64),
      "Other version":dict(version=(6,1),framework=32), "Child missing":dict(failure=True)}
    return dict(sha256=p.sha,imports=len(imports(p)),cases={k:scenario(p,**v) for k,v in cases.items()})

if __name__=="__main__":
    report=test(*map(Path,sys.argv[1:]))
    print(json.dumps(report,indent=2,sort_keys=True))
