"""Build data for a second check of the x64 exception directory by XP itself.

Only the lab CD needs the generated memory images and frame inputs. Replaying a
driver's entry instructions happens offline in an emulator. The XP test loads
non-executable, read-only bytes and calls the system's virtual unwinder on a
private stack. No exception is raised and no driver routine is called.
"""
import hashlib,json,sys
from pathlib import Path
from struct import pack,pack_into
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from amd64_frames import Cs,CS_ARCH_X86,CS_MODE_64,CPU,REG,PE,functions,decode,check

def sha(b):return hashlib.sha256(b).hexdigest()
order=tuple(REG)
initial={k:0x241000300+41*k for k in order}
ret=0x24101F800
def block(index,pc,kind,state,span,stack):
    check(span%8==0 and 0<=span<=8192 and len(stack)==span+128,"test stack size")
    check(stack[span:span+8]==pack("<Q",ret),"sentinel return address")
    return pack("<4I8Q",index,pc,kind,span,*(state[k] for k in order))+stack
def parent_frame(p,parent,index,pc):
    # These continuations reference a preexisting compiler frame. Build a
    # control from its metadata, not by executing an arbitrary original body.
    actions=[]
    while parent:
        _,ops,parent=decode(p,parent)
        actions.extend(ops)
    step=0
    stack=bytearray(b"\xab"*8320)
    saved=set()
    for _,op,k,size in actions:
        if k:
            check(k not in saved,"duplicate save")
            saved.add(k)
            pack_into("<Q",stack,step+size,initial[k])
        if op=="push":step+=8
        if op=="alloc":step+=size
    pack_into("<Q",stack,step,ret)
    live={k:(0x55110000+k if k in saved else initial[k]) for k in order}
    return block(index,pc,2,live,step,stack[:step+128])

def limits(p,md,row,n):
    offsets=[0]
    for i in md.disasm(p.raw(row[0],n),row[0]):
        check(i.address==row[0]+offsets[-1] and i.mnemonic in ("push","mov","sub","xor"),"prologue")
        offsets.append(offsets[-1]+i.size)
    check(offsets[-1]==n and row[0]+n<row[1],"prologue boundary")
    return offsets
def capture(c,md,row,index,records,old):
    n,ops,parent=records[row]
    if parent in old:
        check(n==0 and not ops,"original frame forwarder")
        yield 2,parent_frame(c.p,parent,index,row[0])
        return
    sequence=[row]
    while parent:
        check(parent in records and parent[0]<sequence[-1][0],"new frame ordering")
        sequence.append(parent)
        parent=records[parent][2]
    sequence.reverse()
    if not n and ops:
        prev=[r for r,(m,prior,link) in records.items() if r[0]<row[0] and m and link==records[row][2]
              and [v[1:] for v in prior]==[v[1:] for v in ops]]
        check(len(prev)==1 and len(sequence)>1,"previous saves")
        sequence.insert(-1,prev[0])
    c.prepare()
    c.w(c.top-8192,b"\xab"*8192)
    c.w(c.top+8,b"\x55"*120)
    check(c.end==ret,"return identity")
    for k in order:c.rw(REG[k],initial[k])
    for j in range(4):c.rw(c.regs[j],18+j)
    kind=int(len(sequence)>1)
    for item in sequence:
        prev=0
        for end in limits(c.p,md,item,records[item][0]):
            if end:
                c.u.emu_start(c.base+item[0]+prev,c.base+item[0]+end,count=1)
                check(c.rr(c.ip)==c.base+item[0]+end,"prologue step")
            prev=end
            if item==row:
                rsp=c.rr(c.sp)
                span=c.top-rsp
                state={k:c.rr(REG[k]) for k in order}
                yield kind,block(index,item[0]+end,kind,state,span,c.r(rsp,span+128))
def emit(core,extra,inventory,output=None):
    md=Cs(CS_ARCH_X86,CS_MODE_64)
    saved=json.loads(inventory.read_bytes())["images"]
    summary={}
    if output:output.mkdir()
    for serial,(name,counts) in enumerate(sorted(saved.items())):
        where=(core/name if (core/name).is_file() else extra/name)
        p=PE(where.read_bytes())
        check(p.sha==counts["sha256"] and p.ptr==8,"runtime file identity")
        c=CPU(p,False)
        allrows=functions(p)
        base=counts["original_rows"]
        old=set(allrows[:base])
        records={z:decode(p,z) for z in allrows[base:]}
        check(len(records)==counts["added_rows"],"runtime additions")
        data=bytearray()
        totals=Counter()
        for i,row in enumerate(records,base):
            for kind,part in capture(c,md,row,p.dirs[3][0]+12*i,records,old):
                data.extend(part)
                totals[kind]+=1
        check(totals[2]==counts["original_continuations"],"preexisting frame cases")
        header=pack("<4I",0x31415652,p.size,len(records),sum(totals.values()))
        inputs=header+data
        image=p.image(p.base)
        check(len(image)==p.size,"image length")
        name_a="RT%02d.DAT"%serial
        name_b="RT%02d.BIN"%serial
        if output:
            (output/name_a).write_bytes(image)
            (output/name_b).write_bytes(inputs)
        summary[name]=dict(sha256=p.sha,rows=len(records),primary=totals[0],local=totals[1],stock=totals[2],
                           inputs={name_a:sha(image),name_b:sha(inputs)})
        del c
    print("Unwind test data",{k:sum(r[k] for r in summary.values()) for k in ("rows","primary","local","stock")})
    return summary

if __name__=="__main__":
    core,extra,inventory,report,*other=map(Path,sys.argv[1:])
    data=emit(core,extra,inventory,*other)
    report.write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")
