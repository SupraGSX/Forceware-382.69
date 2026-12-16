"""Recover each stock constructor actually selected by the two late Pascal tables."""
from pathlib import Path
import csv,json
import unicorn as uc
from images import PE,core,check
from providers import CPU,registration,DIES,initialize,decode

def member(cpu,tables,idx,i):
    address=cpu.ptr(tables[idx]+i*cpu.p.ptr)
    return address-cpu.base if address else 0

def origin(cpu,tables,idx,i,stock,baseline):
    choices={k:member(stock,baseline,k,i) for k in (0x37,0x38,0x3a)}
    target=member(cpu,tables,idx,i)
    parent=target
    if target not in choices.values():
        visits=[]
        def track(u,pc,size,context):
            rel=pc-cpu.base
            if rel in choices.values():visits.append(rel)
        # Retrace even a constructor invoked earlier on the other die.
        cpu.u.ctl_flush_tb()
        hook=cpu.u.hook_add(uc.UC_HOOK_BLOCK,track)
        try:initialize(cpu,tables[idx],i*4,DIES[idx])
        finally:cpu.u.hook_del(hook)
        check(visits,("no constructor family",idx,i,hex(target)))
        parent=visits[0]
    return {k for k in choices if choices[k]==parent},target,parent

def neutral(cpu,slot,real,dependency):
    for seed in (0xa7,0xff,0):
        def invoke(fn):
            cpu.w(cpu.mem,bytes(0x8000))
            decode(cpu,0x13800000,0x13800000)
            out=cpu.mem+0x9000
            cpu.w(out-16,bytes((seed,))*0x2020)
            rc=cpu.call(fn,cpu.mem,out)
            return rc,cpu.r(out-16,0x2020),cpu.r(cpu.mem,0x8000)
        check(invoke(real)==invoke(dependency),("nonneutral GP108 constructor",slot))

def probe(cache,folder,moved):
    cpu,ref,x86,x64=[CPU(p,moved) for p in (PE((folder/"nv4_mini.sys").read_bytes()),
        core(cache,"target","sys"),core(cache,"x86","sys"),core(cache,"x64","sys"))]
    tables,selected,old32,old64=map(registration,(cpu,ref,x86,x64))
    getter=int(json.loads((folder/"changes.json").read_text())["files"]["nv4_mini.sys"]["dpu"]["provider"],16)
    rows=[]
    for idx in (0x3b,0x3c):
        die=DIES[idx]
        for i in range(82):
            a,f,g=origin(ref,selected,idx,i,x86,old32)
            b,h,j=origin(cpu,tables,idx,i,x64,old64)
            common=sorted(a&b)
            check(common,("constructor source",idx,i,a,b))
            if (f!=g)!=(h!=j):
                check(die==8 and i in (4,8,55) and f!=g and h==j,"unexpected direct constructor")
                neutral(ref,i,f,g)
                kind="GP107-only wrapper leaves GP108 unchanged"
            else:kind="paired wrappers" if f!=g else "inherited"
            if i==0:
                for c,t,q in ((ref,selected,0xefd3a3),(cpu,tables,getter)):
                    func,out=initialize(c,t[idx],0,die)
                    check(c.ptr(out+26*c.p.ptr)-c.base==q,"active secure getter")
            rows.append(dict(gpu="GP10%d"%die,slot=i,source=" ".join("GP10%d"%DIES[k] for k in common),
                x86=hex(f),x86_parent=hex(g),amd64=hex(h),amd64_parent=hex(j),method=kind))
    return rows

def emit(cache,folder,out):
    rows=probe(cache,folder,False)
    check(rows==probe(cache,folder,True) and len(rows)==164,"relocated constructors")
    with out.open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print("Verified all 164 constructor origins at two load addresses")
if __name__=="__main__":
    import sys
    emit(*map(Path,sys.argv[1:]))
