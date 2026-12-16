"""Check the rebuilt static/optional import lists against XP SP2 export tables.

Use privately extracted DLLs under api32, api64 and sxs-amd64_* directories.
No system libraries are included here. This resolves imports and forwarded
symbols against offline export tables, without invoking a Windows loader.
"""
from pathlib import Path
from collections import Counter
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from interfaces import imports,exports
from images import PE,check

def resolve(registry,mod,key,trail=()):
    mod=mod.lower()
    current=(mod,key)
    check(current not in trail and len(trail)<20,"forwarder cycle")
    match=registry.get(mod,{}).get(key)
    if isinstance(match,int):return len(trail)
    if not match:return None
    newmod,newkey=match.rsplit(".",1)
    if "." not in newmod:
        candidates=[newmod.lower()+suffix for suffix in (".dll",".exe",".sys",".drv") if newmod.lower()+suffix in registry]
        if len(candidates)!=1:return None
        newmod=candidates[0]
    if newkey.startswith("#"):newkey=int(newkey[1:])
    return resolve(registry,newmod,newkey,trail+(current,))

def verify(core,extra,providers,output):
    bases={32:{},64:{}}
    optional={}
    items={}
    for folder in (providers/"api32",providers/"api64",*sorted(providers.glob("sxs-amd64_*"))):
        for p in sorted(folder.iterdir()):
            if not p.is_file():continue
            image=PE(p.read_bytes())
            key=p.name.lower()
            bits=image.ptr*8
            items[p.relative_to(providers).as_posix()]=image.sha
            if folder.name.startswith("sxs-"):
                check(bits==64 and key in ("gdiplus.dll","comctl32.dll"),"wrong alternate provider")
                if key=="comctl32.dll":
                    optional[folder.name]=exports(image)
                    continue
            else:check(bits==int(folder.name[-2:]),"provider architecture")
            check(key not in bases[bits],"duplicate provider")
            bases[bits][key]=exports(image)
    corelog=json.loads((core/"changes.json").read_bytes())["files"]
    extras=json.loads((extra/"components.json").read_bytes())
    for bits in (32,64):
        check(items["api%d/nvcuda.dll"%bits]==corelog["nvcuda%d.dll"%bits]["sha256"],"installed CUDA provider")
    totals=Counter()
    failures=[]
    def missing(file,bits,label,mod,key,at,source):
        failures.append(dict(binary=file,bits=bits,kind=label,module=mod,identifier=key,iat=hex(at),provider=source))
    result={}
    for file,info in sorted({**corelog,**extras}.items()):
        p=PE(((core if file in corelog else extra)/file).read_bytes())
        check(p.sha==info["sha256"],"built image")
        bits=8*p.ptr
        reg=bases[bits]
        details=dict(sha256=p.sha,bits=bits)
        for delay in (False,True):
            label="delay" if delay else "static"
            data=Counter()
            for mod,key,at in imports(p,delay):
                mod=mod.lower()
                answer=resolve(reg,mod,key)
                if answer is None:missing(file,bits,label,mod,key,at,"api%d"%bits)
                else:
                    data["resolved"]+=1
                    data["forwarded"]+=int(answer>0)
                data["requests"]+=1
                if mod=="comctl32.dll" and bits==64:
                    for candidate,mapping in optional.items():
                        if resolve({**reg,mod:mapping},mod,key) is None:missing(file,bits,label,mod,key,at,candidate)
                        else:totals["extra_common_controls_checks"]+=1
            details[label]=dict(data)
            for k,v in data.items():totals[label+"_"+k]+=v
        result[file]=details
    print(dict(totals),len(result),"binaries,",len(items),"providers")
    for row in failures:print("Unresolved",row)
    check(len(bases[64])>0 and len(optional)==2 and len(result)==69,"coverage")
    check(totals["static_resolved"]==totals["static_requests"]==7966,"static imports")
    check(totals["delay_requests"]==1531 and totals["delay_resolved"]==1530,"delay imports")
    # Preserve the one stock Vista delay import as an explicit result.
    # The separate topology_dispatch test verifies the page selector.
    expected=[dict(binary="nvWsS.dll",bits=64,kind="delay",module="comctl32.dll",
                   identifier=345,iat="0x4cc930",provider=name) for name in ("api64",*sorted(optional))]
    check(failures==expected,"unresolved imports differ from the XP SP2 reference")
    output.write_text(json.dumps(dict(files=result,totals=dict(totals),providers=items,
                                      unresolved=failures),sort_keys=True,indent=2)+"\n")

if __name__=="__main__":verify(*map(Path,sys.argv[1:]))
