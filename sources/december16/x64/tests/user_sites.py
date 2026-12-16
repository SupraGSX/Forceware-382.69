"""Recompute the November user-mode changes and cross-check their implementation.

This is an inventory, not an instruction-equivalence proof. A row identifies
a related implementation in each applicable ABI. Edits to PE headers, resource
metadata and relocation records are validated separately by the build. Added
sections are pinned by the full image digest and catalogued separately. Entry
points into them are included in the original section comparison.
"""
from pathlib import Path
import json,csv
from images import PE,member,check,digest
here=Path(__file__).resolve().parent
services={"nvDispS.dll","nvcpl.dll","nvWsS.dll"}

def layout():
    result={}
    def numbers(s):
        return () if s=="-" else tuple(int(x,16) for x in s.split())
    for text in (here/"user_sites.txt").read_text().splitlines():
        if not text or text.startswith("#"):continue
        if text.startswith("["):
            name,native,wow=text.strip("[]").split()
            check(name not in result,"repeated module")
            rows=[]
            result[name]=native,wow,rows
            continue
        source,dest,compat,what=(x.strip() for x in text.split("|"))
        rows.append((numbers(source),numbers(dest),numbers(compat),what))
    return result

def ranges(a,b):
    for name,rva,n,*_ in a.sections:
        if not n or name in (".rsrc",".reloc"):continue
        x=a.raw(rva,n)
        y=b.raw(rva,n)
        if x==y:continue
        start=None
        for i,(u,v) in enumerate(zip(x,y)):
            if u!=v and start is None:start=i
            if start is not None and (u==v or i+1==n):
                end=i+(u!=v)
                yield (rva+start,name,end-start,digest(x[start:end]),digest(y[start:end]))
                start=None

def destinations(meta,root):
    data=(root/meta["file"]).read_bytes()
    check(digest(data)==meta["sha256"],"wrong built image")
    pe=PE(data)
    edits=set()
    for edit in meta["header_edits_and_hooks"]:
        at=int(edit["rva"],16)
        if at<pe.header:continue
        section=next(name for name,start,n,*_ in pe.sections if start<=at<start+n)
        if section in (".rsrc",".reloc"):
            if section==".reloc":check(edit["why"].startswith("retired relocation"),"relocation purpose")
            continue
        edits.add(at)
        raw=bytes.fromhex(edit["after"])
        check(raw==pe.raw(at,len(raw)),("output bytes",at))
    return edits

def emit(root,driver,components,out):
    rows=[];images=json.loads((here/"user_images.json").read_text())
    specs=layout()
    check(images.keys()==specs.keys(),"source inventory")
    core=json.loads((driver/"changes.json").read_bytes())["files"]
    extras=json.loads((components/"components.json").read_bytes())
    added={}
    def target(n,used):
        if n=="-":
            check(not used,"inapplicable ABI")
            return
        expected=destinations(extras[n],components) if n in services else destinations(core[n],driver)
        check(expected==used,(n,"unmapped AMD64/WOW64 changes",sorted(expected^used)))
    def ids(indices):return " ".join(f"{i:x}" for i in indices)
    for name,(native,wow,groups) in specs.items():
        def read(label):
            if name in services:return PE((root/(label+"-cpl")/name).read_bytes())
            return PE(member(root,label,name))
        a,b=read("x86"),read("target")
        check(images[name]=={"stock":a.sha,"reference":b.sha},"wrong x86 image "+name)
        actual={r:info for r,*info in ranges(a,b)}
        added[name]=[dict(name=label,rva=hex(r),size=n,sha256=digest(b.raw(r,n)))
                     for label,r,n,*_ in b.sections if not any(f[0]==label for f in a.sections)]
        claimed={};dest=set();compat=set()
        for starts,sites,sites32,what in groups:
            check(sites and bool(sites32)==(wow!="-"),"ABI mismatch")
            for start in starts or (None,):
                check(start not in claimed,"duplicate range")
                claimed[start]=(sites,sites32,what)
            dest.update(sites)
            compat.update(sites32)
        target(native,dest)
        target(wow,compat)
        for start,(sites,sites32,what) in claimed.items():
            if start is None:
                check(name=="nv4_disp.dll" and sites==(0x141b70,),"unexpected AMD64-only addition")
                source="";details=["",0,"",""]
            else:
                source=f"{start:x}"
                details=actual.pop(start)
            rows.append([name,source,*details,native,ids(sites),wow,ids(sites32),what])
        check(not actual,("missed x86 differences",name,list(actual)))
    check(len(rows)==112 and sum(row[3] for row in rows)==678,"source byte count")
    with out.open("w",encoding="utf8",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("source_file x86_rva section changed before_sha256 after_sha256 native_file amd64_rvas wow64_file wow64_rvas purpose".split())
        w.writerows(rows)
    out.with_name("user-additions.json").write_text(json.dumps(added,sort_keys=True,indent=2)+"\n")
    print("Mapped 111 changed ranges over 678 source bytes in eight x86 user modules and one AMD64-only fix")
