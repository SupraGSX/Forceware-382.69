"""Rebuild additional native and WOW64 installer components in fresh directories."""
from pathlib import Path
import datetime,json,re,sys
from images import PE,member,digest,check
from pebuild import Editor
from build import recipe
import sidebar,topology,cpl_mask,unwind

UI={"nvDispS.dll":sidebar,"nvWsS.dll":topology,"nvcpl.dll":cpl_mask}
DATED={"nvdispco64.dll","nvdispgenco64.dll","NvStereoUtilityOGL.exe"}

def metadata(e):
    # The NVIDIA coinstallers and stereo utility have their own build numbers.
    # Update COFF time and checksum only for those files, as in November.
    name=e.name
    if name in DATED:return
    p=e.p
    r,n=p.dirs[2]
    data=p.raw(r,n)
    edition="7.17" if name=="nvSvS.dll" else "6.14"
    base=bytes.fromhex("11000700" if edition=="7.17" else "0e000600")
    old=base+bytes.fromhex("e11a0d00")
    new=base+bytes.fromhex("4d200d00")
    marker=bytes.fromhex("bd04effe00000100")+old+old
    count=data.count(marker)
    check(count in (1,28,29),"localized resource count "+name)
    for item in re.finditer(re.escape(marker),data):
        e.edit(r+item.start()+8,old+old,new+new,"fixed file and product version")
    for t,u in [(edition+".13.6881",edition+".13.8269"),("368.81","382.69")]:
        before=t.encode("utf-16le")
        if t!="368.81":check(data.count(before)==2*count,"text resource count "+name)
        for item in re.finditer(re.escape(before),data):
            e.edit(r+item.start(),before,u.encode("utf-16le"),"version text "+t)

def build(root,out,day):
    entries=recipe("delivery")["modules"]
    check(len(entries)==59,"additional component inventory")
    dest=Path(out)
    dest.mkdir(parents=True,exist_ok=False)
    result={}
    for name,spec in sorted(entries.items()):
        outer=spec["group"]=="Outer"
        raw=member(root,"x64",name) if outer else (root/"x64-cpl"/name).read_bytes()
        ref=member(root,"target",spec["source"]) if outer else (root/"target-cpl"/spec["source"]).read_bytes()
        check(digest(ref)==spec["target"],"reference payload "+name)
        p=PE(raw)
        check(p.ptr*8==spec["bits"],"component bitness")
        editor=Editor(name,p,spec['sha'],day)
        if name in UI:UI[name].install(editor)
        metadata(editor)
        final,record=editor.finish()
        if name in UI:record["validation"]=unwind.inspect(final,name)
        else:
            check(final.sections==p.sections and final.dirs[:4]==p.dirs[:4] and final.dirs[5:]==p.dirs[5:],"directory drift")
            for section,r,n,o,v,f in p.sections:
                if section!=".rsrc" and n:check(p.raw(r,n)==final.raw(r,n),"non-resource changes "+name)
        check(final.dirs[4]==(0,0) and final.ptr==p.ptr,"PE metadata")
        (dest/name).write_bytes(final.b)
        result[name]=record
    (dest/"components.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    return result

if __name__=="__main__":
    rows=build(Path(sys.argv[1]),Path(sys.argv[2]),datetime.date.fromisoformat(sys.argv[3]))
    print(len(rows),"verified files,",sum(v["runtime_added"] for v in rows.values()),"extra unwind entries")
