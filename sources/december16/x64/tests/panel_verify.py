"""Paired instruction coverage for the three 11-9 control panel page servers."""
import sys,json
from pathlib import Path
from struct import pack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from images import PE,check,digest
from pebuild import checksum
from build import recipe
from dp_cases import Local
from unicorn import x86_const as r
import mask_cases,sidebar_cases,topology_cases

def inline(nvcpl,display,moved):
    d=Local(display,moved)
    n=Local(nvcpl,moved)
    for z in (0,1):
        d.frame(eflags=2+z*64)
        d.step(0x7f898,0x7f89a)
        d.frame(eflags=2+z*64,rbx=0x80004027)
        d.step(0x893ab,0x8943e)
        check(d.rr(r.UC_X86_REG_RBX)==(0x80004027 if z else 0),"overscan capability")
    table=n.mem+0x400
    dst=n.mem+0x800
    ptr=n.mem+0x980
    n.q(n.base+0x159348+0x386d30,table)
    n.q(n.base+0x15935a+0x38c34e,dst-0x91660)
    n.q(table+8,ptr)
    observed=[]
    def cached(p,mask):
        check(p==ptr,"display pointer")
        observed.append(mask)
        return 0x22557711
    n.hook(0x16f3a4,cached,2)
    count=4
    for x in (*[1<<i for i in range(32)],0,0xffffffff,0x101,0x1fe):
        n.w(dst-4,b"\x4b"*12)
        observed.clear()
        n.frame(rbx=x,rdi=0,rsi=1)
        active=bool(x&0xffffff00)
        n.step(0x159339,0x15936a if active else 0x159363)
        check(observed==([x] if active else []),"digital path")
        check(n.i(dst)==(0x22557711 if active else 0x4b4b4b4b),"cached output")
        check(n.i(dst-4)==n.i(dst+4)==0x4b4b4b4b,"cache bounds")
        n.d(dst,x)
        n.frame(rcx=dst-0x91668,r8=0,rbx=7,rdi=19)
        n.step(0x180402,0x180410)
        check(n.rr(n.ax)==7,"HDTV option")
        n.frame(rax=x)
        n.step(0x16ff67,0x16ff90)
        count+=3
    return count

def verify(root,components):
    spec=recipe("delivery")
    meta=json.loads((components/"components.json").read_text())
    check(meta.keys()==spec["modules"].keys(),"component count")
    servers={"nvcpl.dll":mask_cases,"nvDispS.dll":sidebar_cases,"nvWsS.dll":topology_cases}
    report=dict(modules_inspected=len(meta),runs=[])
    binaries={}
    for name,m in meta.items():
        p=PE((components/name).read_bytes())
        o=p.num(60)+24+64
        check(p.sha==m["sha256"] and p.num(o)==checksum(p.b,o) and p.dirs[4]==(0,0),name)
        if name in servers:binaries[name]=p
    for moved in (False,True):
        row={}
        for name,module in servers.items():
            src=PE((root/"target-cpl"/name).read_bytes())
            check(src.sha==spec["modules"][name]["target"],"paired page version")
            row[name]=module.compare(src,binaries[name],meta[name],moved)
        row["inline"]=inline(binaries["nvcpl.dll"],binaries["nvDispS.dll"],moved)
        report["runs"].append(row)
    return report
if __name__=="__main__":
    result=verify(Path(sys.argv[1]),Path(sys.argv[2]))
    print(result)
    if len(sys.argv)>3:Path(sys.argv[3]).write_text(json.dumps(result,indent=2)+"\n")
