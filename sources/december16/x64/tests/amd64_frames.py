"""Check new AMD64 stack records using the linked prologue instructions.

The emulator operates on a private test stack. At each instruction boundary
within the added prologues, reverse the applicable unwind operations, then
compare the reconstructed stack and nonvolatile registers with their entry
values. Stock continuations are checked for parent identity separately.
This does not exercise Windows exception dispatch or simulate all epilogues.
"""
from collections import Counter
import json
from struct import unpack
from capstone import Cs,CS_ARCH_X86,CS_MODE_64
from unicorn import x86_const as r
from images import check,PE,member
from view import functions
from fixtures import CPU

REG={3:r.UC_X86_REG_RBX,5:r.UC_X86_REG_RBP,6:r.UC_X86_REG_RSI,7:r.UC_X86_REG_RDI,
     12:r.UC_X86_REG_R12,13:r.UC_X86_REG_R13,14:r.UC_X86_REG_R14,15:r.UC_X86_REG_R15}

def decode(p,row):
    start,end,x=row
    flags,pro,count,frame=p.raw(x,4)
    check(flags in (1,33) and not frame and pro<=end-start,"unwind header")
    entries=[]
    pos=x+4
    stop=pos+count*2
    offset=pro
    while pos<stop:
        where,op=p.raw(pos,2)
        check(where<=offset,"unwind order")
        offset=where
        kind,info=op&15,op>>4
        pos+=2
        if kind in (0,4):
            check(info in REG,"nonvolatile register")
            displacement=0
            if kind==4:
                displacement=p.num(pos,"<H")*8
                pos+=2
            entries.append((where,("save" if kind else "push"),info,displacement))
        elif kind in (1,2):
            if kind==1:
                check(info in (0,1),"allocation encoding")
                size=(p.num(pos) if info else 8*p.num(pos,"<H"))
                pos+=4 if info else 2
            else:size=info*8+8
            check(size>0 and size%8==0,"stack allocation")
            entries.append((where,"alloc",0,size))
        else:raise ValueError(("unrecognized operation",kind))
    check(pos==stop,"truncated unwind data")
    parent=None
    if flags==33:
        check(all(op=="save" for _,op,_,_ in entries),"chained updates")
        parent=unpack("<III",p.raw((pos+3)&~3,12))
    return pro,entries,parent

def execute(c,md,order,records):
    c.prepare()
    initial={k:c.mem+0x300+41*k for k in REG}
    for k,v in initial.items():c.rw(REG[k],v)
    c.w(c.top-0x6000,b"\xab"*0x6000)
    for j in range(1,5):c.rw(c.regs[j-1],j+17)
    seen=[]
    points=0
    def restore(active,boundary):
        state={k:c.rr(reg) for k,reg in REG.items()}
        rsp=c.rr(c.sp)
        changed=set()
        for where,kind,index,value in active:
            if where>boundary:continue
            if index:
                check(index not in changed,"duplicated register save")
                changed.add(index)
                # Require the saved value even if the register is still live.
                state[index]=c.ptr(rsp+value)
            if kind=="push":rsp+=8
            if kind=="alloc":rsp+=value
        check(state==initial and rsp==c.top and c.ptr(rsp)==c.end,
              ("failed restoration",hex(order[-1][0]),boundary,hex(rsp),state))
    for row in order:
        pro,entries,_=records[row]
        start=row[0]
        limits=[0]
        for i in md.disasm(c.p.raw(start,pro),start):
            check(i.address==start+limits[-1] and i.mnemonic in ("push","sub","mov","xor"),"prologue instruction")
            limits.append(i.address+i.size-start)
        check(limits[-1]==pro,"incomplete prologue")
        check(all(x[0] in limits for x in entries),"offset inside instruction")
        restore(entries+seen,0)
        points+=1
        for start_offset,after in zip(limits,limits[1:]):
            c.u.emu_start(c.base+start+start_offset,c.base+start+after,count=1)
            check(c.rr(c.ip)==c.base+start+after,"prologue flow")
            restore(entries+seen,after)
            points+=1
        seen=[(0,op,k,off) for _,op,k,off in entries]+seen
    return points,c.top-c.rr(c.sp)
def inspect(p,stock,count):
    current=functions(p)
    original=functions(stock)
    check(current[:len(original)]==original and len(current)-len(original)==count,"runtime table prefix")
    added=current[len(original):]
    records={r:decode(p,r) for r in added}
    prior=set(original)
    md=Cs(CS_ARCH_X86,CS_MODE_64)
    jobs=[]
    chain_old=chain_new=0
    for row,(pro,ops,parent) in records.items():
        if parent in prior:
            check(pro==0 and not ops,"continuation changes stack")
            check(p.raw(parent[2],4)==stock.raw(parent[2],4),"original link")
            chain_old+=1
            continue
        if parent:chain_new+=1
        order=[row]
        while parent:
            check(parent in records and parent[0]<order[-1][0],"parent ordering")
            order.append(parent)
            parent=records[parent][2]
        order.reverse()
        if not pro and ops:
            # A continuation can retain saves performed by an earlier block.
            same=[r for r,(n,actions,base) in records.items() if
                  r[0]<row[0] and base==records[row][2] and n and
                  [k[1:] for k in actions]==[k[1:] for k in ops]]
            check(len(same)==1 and len(order)>1,"missing saved state predecessor")
            order[-1]=same[0]
        jobs.append(order)
    runs=[]
    for moved in (False,True):
        cpu=CPU(p,moved)
        checks=[execute(cpu,md,order,records) for order in jobs]
        runs.append({"boundaries":sum(a for a,b in checks),"max_frame_bytes":max((b for a,b in checks),default=0)})
    check(runs[0]==runs[1],"relocated stack check")
    return dict(sha256=p.sha,original_rows=len(original),added_rows=count,original_continuations=chain_old,
                local_continuations=chain_new,primary=count-chain_old-chain_new,**runs[0])

def emit(root,core,extra,out):
    a=json.loads((core/"changes.json").read_bytes())["files"]
    b=json.loads((extra/"components.json").read_bytes())
    result={}
    for name,meta in sorted({**a,**b}.items()):
        if not meta["runtime_added"]:continue
        p=PE(((core if name in a else extra)/name).read_bytes())
        stock=PE(member(root,"x64",name) if name in a else (root/"x64-cpl"/name).read_bytes())
        check(p.ptr==stock.ptr==8 and p.sha==meta["sha256"] and stock.sha==meta["stock"],"image identity")
        result[name]=inspect(p,stock,meta["runtime_added"])
    totals=Counter()
    for v in result.values():
        for k in ("primary","added_rows","original_continuations","local_continuations","boundaries"):totals[k]+=v[k]
    check(totals["added_rows"]==345 and totals["primary"]==270,"runtime count")
    report=dict(images=result,per_base=dict(totals),load_addresses=["preferred","relocated"])
    out.write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
    print("AMD64 unwind tests",dict(totals),flush=True)
