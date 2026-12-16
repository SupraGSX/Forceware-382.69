"""Cross-check original x86 miniport byte changes against AMD64 implementation sites.

The section comparison includes every file-backed byte except PE headers and
.reloc. The latter also holds injected x86 code and data, whose callers are
covered by this map. Changed bytes within four bytes are grouped. A site may
span instruction operands, and several sites may belong to a single edit.
The table identifies implementations. It cannot establish hardware parity.
"""
from pathlib import Path
from struct import unpack
import csv,json,sys
from images import core,PE,check,digest

def diff(a,b):
    count=0
    for label,rva,length,*_ in a.sections:
        if label==".reloc":continue
        x,y=a.raw(rva,length),b.raw(rva,length)
        if x==y:continue
        begin=end=None
        for j,(v,w) in enumerate(zip(x,y)):
            if v==w:continue
            count+=1
            if begin is None or j-end>4:
                if begin is not None:yield label,rva+begin,end-begin+1
                begin=j
            end=j
        if begin is not None:yield label,rva+begin,end-begin+1
    check(count==1101,("changed source bytes",count))

def branch(p,offset):
    op=p.raw(offset,1)
    check(op in (b"\xe8",b"\xe9"),"expected near branch")
    return offset+5+unpack("<i",p.raw(offset+1,4))[0]

def old_selector(p,site):
    start=site if p.raw(site,1)==b"\xe9" else site-1
    dst=branch(p,start)
    if site==0x775c36:
        check(p.raw(dst,4)==bytes.fromhex("9c6089fe"),"old fan admission")
        dst=branch(p,dst+4)
    body=p.raw(dst,60)
    check(bytes.fromhex("e3c2dc00") in body and bytes.fromhex("bc010000") in body,("old selector",hex(site)))
    return dst

def check_sites(cache,p,m):
    a,b,c=[core(cache,tag,"sys") for tag in ("x86","target","x64")]
    edits={int(x["rva"],16):x for x in m["header_edits_and_hooks"] if int(x["rva"],16)>=0x1000}
    check(p.sha==m['sha256'] and c.sha==m["stock"],"miniport provenance")
    claims={}
    for line in Path(__file__).with_name("miniport_sites.txt").read_text().splitlines():
        x,y,label=line.split(" ",2)
        for token in x.split(","):
            addr=int(token,16)
            check(addr not in claims,"duplicate x86 location")
            claims[addr]=(y,label)
    actual=list(diff(a,b))
    found={i for _,i,_ in actual}
    check(set(claims)==found,("source map delta",[hex(k) for k in set(claims)^found]))
    out=[]
    seen=set()
    for section,pos,n in actual:
        route,desc=claims[pos]
        target=[]
        before=a.raw(pos,n)
        after=b.raw(pos,n)
        if route=="-":
            kind="historical provider"
            old_selector(b,pos)
        elif route.startswith("!"):
            kind="preserved signed data"
            site=int(route[1:],16)
            check(p.raw(site,6)==b"368.81" and b"382.69"==b.raw(pos-1,6),"certificate versions")
            check(c.raw(site-1024,4096)==p.raw(site-1024,4096),"COPP original bytes")
            target=[site]
        elif route.startswith("@"):
            kind="registered methods"
            target=[int(k,16) for k in route[1:].split(",")]
            for die in ("GP107","GP108"):
                key="late."+die+".dpu.methods"
                check(key in m["sections"],"DPU methods")
            for site in target:
                check(p.raw(site,7)==c.raw(site,7),"DPU dispatcher")
        else:
            if route.startswith("^"):
                kind="x86 branch repair"
                route=route[1:]
                check(b.raw(0x657f55,6).hex()=="0f85751f8a00" and
                      b.raw(0xef9ed0,4).hex()=="8b442424" and branch(b,0xef9ed4)==0x658145,
                      "secondary interrupt branch")
            else:kind="mapped"
            for site in (int(k,16) for k in route.split(",")):
                check(site in edits,("missing AMD64 edit",hex(site)))
                edit=edits[site]
                for name,machine in (("before",c),("after",p)):
                    raw=bytes.fromhex(edit[name])
                    check(machine.raw(site,len(raw))==raw,("edit mismatch",name,hex(site)))
                target.append(site)
                seen.add(site)
        out.append(dict(section=section,x86_rva=hex(pos),span=n,changed=sum(x!=y for x,y in zip(before,after)),
                        kind=kind,amd64_rvas=" ".join(map(hex,target)),purpose=desc))
    check(seen==set(edits),("unmapped AMD64 edits",[hex(k) for k in set(edits)-seen]))
    return out

def emit(cache,folder,output):
    s="nv4_mini.sys"
    m=json.loads((folder/"changes.json").read_bytes())["files"][s]
    rows=check_sites(cache,PE((folder/s).read_bytes()),m)
    with open(output,"w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("miniport",len(rows),"ranges",sum(k["changed"] for k in rows),"changed original-section bytes",digest(output.read_bytes()))

if __name__=="__main__":
    emit(*map(Path,sys.argv[1:]))
