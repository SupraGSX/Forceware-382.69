"""Compute profile extension for GP108 only. Independently preserve both XP64 DLLs."""
import datetime,json,os
from pathlib import Path
from images import PE,member,check,text_section
from pebuild import Editor,assemble,timestamp
import unwind

def pins():
    return json.loads((Path(__file__).resolve().parents[1]/"recipes/compute.json").read_text())

def adapt_native(e,entry):
    p=e.p
    check(p.raw(entry+0x23,15)==bytes.fromhex("4883f8050f8795000000ba35000000"),"native bitset")
    check(p.raw(entry+0xf5,3)==bytes.fromhex("488d05") and p.raw(entry+0x192,6)==bytes.fromhex("8b830c0d0000"),"native joins")
    second=entry+0xfc+p.num(entry+0xf8,"<i")
    p.off(second,8)
    b=assemble("compute.asm",ENTRY=entry,DEST=e.here(code=True),SECOND=second)
    r=e.fn("gp108.capability",b,chain=entry+0xc2)
    e.edit(entry+0x26,b"\x05",b"\x06","last Pascal bit position")
    e.edit(entry+0x2e,b"\x35",b"\x75","include GP108 in shared setup")
    e.hook(entry+0xc2,"4881e930010000",r,"GP108 limits")

def adapt_wow(e,entry,target):
    # Copy only the three relocation-free deltas in otherwise identical code.
    reloc={a+i for a,_ in e.p.relocs() for i in range(4)}
    for off,n in [(0x5c,5),(0x11c,6),(0x2a0,118)]:
        at=entry+off
        check(not reloc.intersection(range(at,at+n)),"WOW64 relocated operand")
        e.edit(at,e.p.raw(at,n),target.raw(at,n),"GP108 WOW64 capability")
    check(text_section(PE(bytes(e.b)))==text_section(target),"unexpected code changes")

def build(root,out,day):
    results={}
    for base,(x,y,orig,wp,np,tp) in pins().items():
        target=PE(member(root,"target",base+"32.dll"))
        check(target.sha==tp,"compute input")
        for bits,pin in [(64,np),(32,wp)]:
            name=f"{base}{bits}.dll"
            e=Editor(name,PE(member(root,"x64",name)),pin,day)
            if bits==64:adapt_native(e,y)
            else:adapt_wow(e,x,target)
            e.versions()
            final,meta=e.finish()
            if bits==64:meta["validation"]=unwind.inspect(final,name)
            path=out/name
            path.write_bytes(final.b)
            os.utime(path,(timestamp(day),)*2)
            print(name,final.sha,len(final.b),flush=True)
            results[name]=meta
    return results

if __name__=="__main__":
    import sys
    out=Path(sys.argv[2])
    out.mkdir(parents=True,exist_ok=True)
    meta=build(Path(sys.argv[1]),out,datetime.date.fromisoformat(sys.argv[3]))
    (out/"compute-changes.json").write_text(json.dumps(meta,indent=2,sort_keys=True)+"\n")
