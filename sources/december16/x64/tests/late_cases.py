"""Compare the installed late Pascal registration, constructors and GR methods."""
from struct import pack
import unicorn as uc
from images import check
import providers as pr
import early
from late import ROWS, mapped_rows, ORIGINAL, BORROW_104, T4, T6

def registration(c,tables,stock,reference,sym):
    check(list(tables.items())==list(stock.items())+[(0x3b,c.base+sym("late.GP107.table")),(0x3c,c.base+sym("late.GP108.table"))],"registration order")
    for k in (0x3b,0x3c):
        label=f"GP10{pr.DIES[k]}"
        for i in range(82):
            ptr=c.ptr(tables[k]+i*8)
            name=next((name for name,j in mapped_rows(pr.DIES[k]).items() if i==j),None)
            if name:expected=c.base+sym("late."+label+"."+name)
            else:expected=c.ptr(c.base+(T4 if i in BORROW_104 else T6)+8*i)
            check(expected==ptr,("constructor",label,i,hex(ptr),hex(expected)))
    check(list(tables)==list(pr.registration(reference)),"unmatched chip families")

def objects(c,ref,tabs,sym,records):
    xtabs=pr.registration(ref)
    result={}
    for idx in (0x3b,0x3c):
        die=pr.DIES[idx]
        label=f"GP10{die}"
        rows=pr.observe(c,idx,tabs[idx],pr.slots(True))
        baseline=pr.observe(ref,idx,xtabs[idx],pr.slots(True))
        actual=pr.payloads(rows)
        check(actual==pr.payloads(baseline)==pr.payloads(records[label]["getters"]),("firmware",label))
        check(len(rows)==73 and sum(v is None for v in actual.values())==9,"descriptor coverage")
        # Invoke the outer class selector on the whole DPU instance.
        # Both XP releases use the same final 391 provider on both dies.
        for cpu,table in ((c,tabs[idx]),(ref,xtabs[idx])):
            _,methods=pr.initialize(cpu,table,pr.OBJECTS["dpu"],die)
            owner=methods-(0x798 if cpu.wide else 0x3d0)
            for i,resource in enumerate(range(0x21a,0x21d)):
                addr=cpu.call(0x129a70 if cpu.wide else 0x51e870,owner,resource)
                r=pr.unpack_resource(cpu,addr)
                check((r["size"],r["sha256"])==actual[f"dpu[{481+i}]"],"full DPU resource selection")
                if resource==0x21b:
                    check(cpu.i(cpu.base+int(r["rva"],16)+12)==0x01698d1a,"DPU firmware version")
        guarded=0
        for obj,index in mapped_rows(die).items():
            fn=c.ptr(tabs[idx]+8*index)-c.base
            out=c.mem+0x9000
            def invoke(address):
                c.w(out-16,b"\xa7"*0x2020)
                rc=c.call(address,c.mem,out)
                check(c.r(out-16,16)==c.r(out+0x2000,16)==b"\xa7"*16,"bound")
                return rc,c.r(out,0x2000)
            for chip in [0,0x124,0x132,0x134,0x136,0x137,0x138,0x147,0x148,0x1ff]:
                early.identity(c,chip)
                before=invoke(ORIGINAL[obj])
                after=invoke(fn)
                if chip!=0x130+die and not (chip==0 and obj=="gpu"):
                    check(before==after,("wrong owner",label,obj,chip))
                    guarded+=1
                else:
                    slots=set(x//4 for x in pr.slots(True).get(obj,()))
                    slots.update({"gpu":[24,28,41],"gr":[8,14,216,246],"bus":[1],"clock":[87],"perf":[17 if die==7 else 1],"power":[17]}.get(obj,[]))
                    check(before[0]==after[0],"changed constructor return")
                    for offset in range(0,0x2000,8):
                        if offset//8 not in slots:
                            check(before[1][offset:offset+8]==after[1][offset:offset+8],("unexpected mutation",label,obj,offset))
        def method(cpu,table,obj,slot):
            _,out=pr.initialize(cpu,table,ROWS[obj]*4,die)
            return cpu.ptr(out+slot*cpu.p.ptr)-cpu.base
        for obj,slot,values in (("gr",8,[0x540,0x800]),("gr",14,[0x30,0x300,0x300])):
            for mask in range(1<<len(values)):
                for cpu,table in [(c,tabs[idx]),(ref,xtabs[idx])]:
                    f=method(cpu,table,obj,slot)
                    out=cpu.mem+0xc000
                    cpu.w(out,b"\xa5"*0x40)
                    args=[out+16*i+4 if mask>>i&1 else 0 for i in range(len(values))]
                    check(cpu.call(f,cpu.mem,cpu.mem+0x9000,*args)==0,"GR return")
                    expected=bytearray(b"\xa5"*0x40)
                    for j,k in enumerate(args):
                        if k:expected[k-out:k-out+4]=pack("<I",values[j])
                    check(cpu.r(out,0x40)==expected,"GR output")
        native=method(c,tabs[idx],"gpu",41)
        orig=method(ref,xtabs[idx],"gpu",41)
        for k in list(range(256))+[0x10000,0xffffffff]:
            check(c.call(native,c.mem,k)==ref.call(orig,ref.mem,k),("Class",die,k))
        f=method(c,tabs[idx],"gr",246)
        obj=c.mem+0x9000
        def caps(fn):
            c.w(obj,bytes(0x2000))
            status=c.call(fn,c.mem,obj)
            return status,bytearray(c.r(obj,0x2000))
        s,m=caps(0xcc060)
        check(m[0xbe5]==1,"GP104 feature is absent")
        m[0xbe5]=0
        check(caps(f)==(s,m),"late GR capabilities")
        f=method(c,tabs[idx],"gr",216)
        call=c.mem+0x15000
        output=c.mem+0x12000
        def query(u,pc,n,user):
            sp=c.rr(c.sp)
            check(sp%16==8 and c.rr(c.regs[0])==c.mem and c.rr(c.regs[1])==0x17,"GR query ABI")
            c.rw(c.ax,output)
            c.rw(c.ip,c.ptr(sp))
            c.rw(c.sp,sp+8)
        h=c.u.hook_add(uc.UC_HOOK_CODE,query,begin=call,end=call)
        c.w(obj+0x2a8,pack("<Q",call))
        c.w(obj+0xc00,pack("<Q",c.mem))
        c.w(output,b"\xac"*0x200)
        try:check(c.call(f,c.mem,obj)==0,"GFXP result")
        finally:c.u.hook_del(h)
        expected=bytearray(b"\xac"*0x200)
        for k,v in zip([0x154,0x158,0x15c,0x160,0x170,0x174],[0xe94,0xe94,0x4a0,0x100,0x200,0x200]):
            expected[k:k+4]=pack("<I",v)
        check(c.r(output,0x200)==expected,"GFXP layout")
        result[label]=dict(firmware_slots=73,empty=9,selector_cases=258,guarded=guarded,gr_optional=12,capability=True,gfxp=True)
    return result

def handoff(native,ref):
    """Compare every valid header and representative changed fields to the final x86 copy."""
    by_generation=[(0xf693bc,0),(0xfe637c,7),(0x103f05c,1),(0xe34550,1),
                   (0xe6b7c0,0),(0xe6add0,7),(0xcf65c0,7)]
    registry={c:pr.registration(c) for c in (native,ref)}
    count=changed=relative=0
    totals={}
    for chip in (0x120,0x132,0x134,0x136,0x137,0x138,0x139):
        index=next((i for i,d in pr.DIES.items() if d==chip-0x130),None)
        for owner in ("selected","other","absent"):
            for c in (native,ref):
                anchor=c.mem+0x10000
                base=0x2a0 if c.wide else 0x154
                address=anchor+base
                c.w(anchor,bytes(0x2000))
                if owner!="absent":
                    k=index if owner=="selected" and index else 0x37
                    pr.decode(c,0x12000000,(0x130+pr.DIES[k])<<20)
                    fn=c.ptr(registry[c][k])
                    c.call(fn-c.base,c.mem,address)
                    check(c.ptr(address+26*c.p.ptr)!=0,"provider absent")
                c.w(c.mem+(0x1fc8 if c.wide else 0x16e0),pack(c.p.fm,anchor if owner!="absent" else 0))
            for offset,kind in by_generation:
                hdr=ref.p.raw(offset,656)
                data=bytearray(pack("<15I",*[i*0x1020304 for i in range(15)]))
                if offset==0xe34550:
                    for a,v in [(4,0),(20,0x1a04),(24,0),(36,0x2508)]:
                        data[a:a+4]=pack("<I",v)
                def trial(n=56,cap=256,tag=kind,metadata=hdr,source=bytes(data)):
                    nonlocal count,changed,relative
                    args=(chip,tag,n,cap,metadata,source)
                    expected=ref.run_case(*args)
                    observed=native.run_case(*args)
                    check(observed==expected,("WPR mismatch",hex(chip),hex(offset),kind,tag,n,cap,owner,expected,observed))
                    count+=1
                    if not observed[0]:
                        check(len(observed[1])==84,"unexpected translated copy")
                        changed+=1
                        if kind==0:
                            test=(int.from_bytes(source[52:56],"little")-12)&0xffffffff
                            check(int.from_bytes(observed[1][80:84],"little")==test,"PMU final field")
                            relative+=1
                    return not observed[0]
                translated=trial()
                required=chip in (0x132,0x134,0x136,0x137,0x138)
                if offset in (0xf693bc,0xfe637c,0x103f05c):
                    required=chip in (0x137,0x138) and owner=="selected"
                check(translated==required,("provider scope",chip,owner,offset))
                if translated:totals[hex(offset)]=totals.get(hex(offset),0)+1
                trial(n=52)
                trial(n=60)
                trial(cap=128)
                trial(tag=6)
                trial(metadata=None)
                for o in (0,8,12,92,116,120,128):
                    damaged=bytearray(hdr)
                    damaged[o]^=1
                    trial(metadata=bytes(damaged))
                for o in (4,20,24,36,52):
                    damaged=bytearray(data)
                    damaged[o]^=1
                    trial(source=bytes(damaged))
                if kind==0:
                    trial(source=bytes(60))
    check(len(totals)==7 and relative>0,"missing headers")
    return dict(cases=count,translated=changed,pmu_relative=relative,positive=totals)
