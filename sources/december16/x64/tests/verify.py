"""Run the built images at two bases. Emulation provides no hardware qualification."""
import argparse,json,sys,datetime
from pathlib import Path
from struct import pack
from itertools import product
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from images import check,core,member,digest,PE
from pebuild import checksum
from build import recipe,STAGES,PINS
import fixtures as f, providers as pr,early,descriptor,worker,display,icd,version
import unicorn as uc

def vpr_flash(c,sym):
    # Reproduce the A02 first fault with actual native selector writes.
    # The two signature choices use the stock callback at 37C320.
    values=[c.ptr(c.base+sym("vpr.pointers")+j*8) for j in range(6)]
    work=c.base+sym("vpr.image")
    original=c.base+sym("payload.vpr.0")
    check(values[0]==work and work%4096==0,"VPR address")
    check(c.i(values[4])==0xc00 and c.i(values[5])==0,"VPR index")
    before=c.r(original,0xd00)
    check(c.r(work,0xd00)==before,"VPR initial payload")
    for section,r,n,o,vs,flags in c.p.sections:
        if section.startswith(".x64"):
            begin=(r+4095)&-4096
            end=(r+vs+4095)&-4096
            perm={".x64tx":uc.UC_PROT_EXEC|uc.UC_PROT_READ,".x64rw":uc.UC_PROT_READ|uc.UC_PROT_WRITE,".x64rd":uc.UC_PROT_READ}
            c.u.mem_protect(c.base+begin,end-begin,perm[section])
    gpu=c.mem
    obj=gpu+0xb000
    stub=gpu+0x14c00
    c.w(gpu+0x1ef0,pack("<Q",obj))
    c.w(obj+0x7a8,pack("<Q",stub))
    c.w(stub,bytes.fromhex("8b4108c3"))
    for n in (0,1,0,1):
        c.w(gpu+8,pack("<I",n))
        check(c.call(0x37c320,gpu,0,work,*values[2:])==0,"signature operation")
        expected=before[:0xc00]+c.r(values[2+n],16)+before[0xc10:]
        check(c.r(work,len(before))==expected and c.r(original,len(before))==before,"VPR signature range")
    return {"writes":4,"signature_bytes":16,"offset":3072,"template_unchanged":True}

def module(root,stage,meta,x,y,p,moved):
    enabled=[0x130+n for n in STAGES[stage]]
    c,old,ref=[f.CPU(q,moved) for q in (p,y,x)]
    result=dict(base=hex(c.base))
    sym=lambda k:int(meta["sections"][k]["rva"],16)
    result["identities"]=len(f.chip_lookup(c))
    result["class_pairs"]=[a["pairs"] for a in f.class_getters(c)]
    result["decoded"]=pr.identity(c)
    tabs=pr.registration(c)
    if stage=="desktop":
        check(c.r(c.base+0x51dd70,7)==ref.r(ref.base+0x874910,7)==b"382.69\0","RM release")
        check(p.raw(0x51dd80,48)==y.raw(0x51dd80,48),"DVS provenance")
        check(p.raw(0x936000,0x2000)==y.raw(0x936000,0x2000),"signed certificate area changed")
        result["rm_release"]="382.69"
        import late_cases
        late_cases.registration(c,tabs,pr.registration(old),ref,sym)
    else:check(tabs==pr.registration(old),"registration array changed")
    for k in tabs:
        check(list(pr.registration(c,k))==list(tabs)[:list(tabs).index(k)+1],"failure ignored")
    result["registration"]=len(tabs)
    cnt=0
    names={int(k,16) for k in meta["names"]["changed"]}
    for dev,sub in f.records(x,"target")+[(0xffff,0),(0x1b06,0x1234),(0x1d01,0xffff)]:
        reference=ref if dev in names else old
        check(c.call(0x15abc0,dev)==reference.call(0x547a40 if reference==ref else 0x15abc0,dev),"existence")
        for detail in (0,1):
            a=f.name_query(c,dev,sub,detail)
            b=f.name_query(reference,dev,sub,detail)
            if detail and dev in names and a[0]==b[0]==0:
                # Partial tables are compact. Independently check the reported row owns this key.
                check(0<=a[2]<meta["names"]["total"],"row range")
                r=sym("rm.products")+a[2]*24
                check(p.num(r,"<H")==dev and p.num(r+2,"<H") in (0,sub),"result row")
                check(a[:2]==b[:2],("product",hex(dev),a,b))
            else:check(a==b,("name",hex(dev),a,b))
        cnt+=1
    result["name_cases"]=cnt
    result["board"]=f.name_query(c,0x1b06,0,True)[1]
    reference=recipe("providers")["results"]
    check(result["board"]=="NVIDIA GeForce GTX 1080 Ti","board name")
    entries={}
    spent=0
    for idx in (0x37,0x38,0x3a):
        die=pr.DIES[idx]
        label=f"GP10{die}"
        use=die in STAGES[stage]
        target=reference["target" if use else "x64"]["dies"][label]
        rows=pr.observe(c,idx,tabs[idx],pr.slots(False))
        actual=pr.payloads(rows)
        check(actual==pr.payloads(target["getters"]),("firmware",label))
        for key in ("secure","signed_sec2"):
            offset=2*pr.OBJECTS[key]
            fn=old.ptr(tabs[idx]+offset)-old.base
            alt=c.ptr(tabs[idx]+offset)-c.base
            check((fn!=alt)==use,"constructor scope")
            def invoke(address):
                out=c.mem+0x9000
                c.w(out-16,b"\xa7"*0x2020)
                rc=c.call(address,c.mem,out)
                check(c.r(out-16,16)==c.r(out+0x2000,16)==b"\xa7"*16,"bound")
                return rc,c.r(out,0x2000)
            for chip in (0,0xe7,0x117,0x120,0x124,0x130,0x132,0x134,0x136,0x137,0x138,0x162,0x1ff):
                early.identity(c,chip)
                rc,before=invoke(fn)
                r2,after=invoke(alt)
                expected=bytearray(before)
                if use and chip==0x130+die:
                    for j in (range(26,37,2) if key=="secure" else range(35,38)):
                        expected[j*8:j*8+8]=pack("<Q",c.base+sym(f"getter.{key}[{j}]"))
                check(rc==r2 and bytes(expected)==after,("object mutation",key,chip))
                spent+=1
        _,out=pr.initialize(c,tabs[idx],0x6c,die)
        cb=c.ptr(out+0x288)-c.base
        check(cb==sym("vpr.select"),"registered VPR")
        entries[label]=dict(redirected=use,descriptors=len(rows),empty=sum(v is None for v in actual.values()))
    result.update(providers=entries,guarded_constructors=spent)
    if stage=="desktop":
        result["late"]=late_cases.objects(c,ref,tabs,sym,reference["target"]["dies"])
        import edid
        result["edid"]=edid.compare(x,p,moved)
        result["cta"]=edid.additional(x,p,moved)
        import link_cases
        result["links"]=link_cases.verify(root,x,p,moved,meta)
        import dp_cases
        result["displayport"]=dp_cases.mini(p,moved)
        import audio_cases
        result["audio"]=audio_cases.compare(x,p,moved,meta)
        import hdmi_cases
        result["hdmi"]=hdmi_cases.compare(x,p,moved,meta)
        import policy
        result["pmgr"]=policy.verify(x,p,moved,meta["c"]["pmgr"]["exports"])
        import ddr4_cases
        result["ddr4"]=ddr4_cases.verify(x,p,moved)
        import dpu_cases
        result["dpu"]=dpu_cases.verify(x,p,moved,meta)
        import boot391_cases
        result["boot391"]=boot391_cases.verify(x,p,moved,meta)
        import surface_cases
        result["surface"]=surface_cases.verify(x,p,moved,meta)
        import startup_cases
        result["startup"]=startup_cases.verify(x,p,moved,meta)
        import edid_length_cases
        result["edid_length"]=edid_length_cases.verify(x,p,moved,meta)
        import effective391_cases
        result["effective391"]=effective391_cases.verify(x,p,moved,meta)
        import gating391_cases
        result["gating391"]=gating391_cases.verify(x,p,moved,meta)
        import errata391_cases
        result["errata391"]=errata391_cases.verify(x,p,moved,meta)
        import chip391_cases
        result["chip391"]=chip391_cases.verify(x,p,moved,meta)
        import rpc_cases
        result["rpc"]=rpc_cases.verify(x,p,moved,meta)
        import pmu_wait_cases
        result["pmu_wait"]=pmu_wait_cases.verify(x,p,moved,meta)
        import lifecycle_cases
        result["lifecycle"]=lifecycle_cases.verify(x,p,moved,meta)
        import pg391_cases
        result["pg391"]=pg391_cases.verify(x,p,moved,meta)
        import counter_read_cases
        result["counter_read"]=counter_read_cases.verify(x,p,moved,meta)
        import counters391_cases
        result["counters391"]=counters391_cases.verify(x,p,moved,meta)
        import perf391_cases
        result["perf391"]=perf391_cases.verify(x,p,moved,meta)
        import buffer391_cases
        result["buffer391"]=buffer391_cases.verify(x,p,moved,meta)
        import voltage391_cases,board391_cases
        result["voltage391"]=voltage391_cases.verify(x,p,moved,meta)
        result["board391"]=board391_cases.verify(x,p,moved,meta)
        import clock391_cases
        result["clock391"]=clock391_cases.verify(x,p,moved,meta)
        import vfe391_cases
        result["vfe391"]=vfe391_cases.verify(x,p,moved,meta)
        import plan391_cases
        result["plan391"]=plan391_cases.verify(x,p,moved,meta)
        import clockcmd391_cases
        result["clockcmd391"]=clockcmd391_cases.verify(x,p,moved,meta)
        import curve391_cases
        result["curve391"]=curve391_cases.verify(x,p,moved,meta)
        import rom391_cases
        result["rom391"]=rom391_cases.verify(x,p,moved,meta)
        import fan391_cases
        result["fan391"]=fan391_cases.verify(x,p,moved,meta)
        result["fan_native"]=fan391_cases.serializers(x,p,moved,meta)
        import pmgr391_cases
        result["pmgr391"]=pmgr391_cases.verify(x,p,moved,meta)
        import powertables391_cases
        result["powertables391"]=powertables391_cases.verify(x,p,moved,meta)
    result["vpr"]=early.compare_vpr(c,reference["x64"]["dies"]["GP102"]["vpr"],reference["target"]["dies"]["GP102"]["vpr"],cb,enabled)
    result["vpr_writes"]=vpr_flash(c,sym)
    a,b,d=[descriptor.Handoff(z,moved) for z in (x,y,p)]
    wpr_meta=x.raw(0xcf65c0,656)
    headers=[wpr_meta,None,wpr_meta[:12]+bytes(4)+wpr_meta[16:],wpr_meta[:0x5c]+bytes(4)+wpr_meta[0x60:]]
    translated=cases=0
    for chip,kind,n,cap,hdr,seed in product([0x120,0x124,0x130,0x132,0x134,0x136,0x139],[1,7],[52,56,60],[128,256],headers,[0,0xfffffff1,0x12345678]):
        data=pack("<15I",*[(seed+k*0x1020304)&0xffffffff for k in range(15)])
        args=chip,kind,n,cap,hdr,data
        want=(a if chip in enabled else b).run_case(*args)
        got=d.run_case(*args)
        check(got==want,("descriptor",chip,kind,n,cap))
        translated+=int(not got[0])
        cases+=1
    check(translated==3*len([d for d in enabled if d<=0x136]),"descriptor success")
    result["descriptors"]=dict(cases=cases,translated=translated)
    if stage=="desktop":result["wpr_all"]=late_cases.handoff(d,a)
    a=worker.Worker(x,moved)
    b=worker.Worker(y,moved)
    d=worker.Worker(p,moved,sym("vfe.owned"))
    for chip in range(512):
        check(d.choose(chip)==(chip in enabled) and not b.choose(chip),"callback coverage")
        if chip in enabled:check(a.choose(chip),"reference worker")
    for case in ("normal","busy","no_gpu","no_object","no_vfe","inactive","disabled","fetch_error"):
        want=a.simulate(case)
        got=d.simulate(case)
        check(got==want and got['events'].count('unlock')==int(case!="busy"),("worker",case,want,got))
    for mask in range(32):
        check(a.simulate("normal",mask)==d.simulate("normal",mask),"worker state")
    result["worker"]=dict(selection=512,error_and_normal=8,states=32)
    return result

def shader_records(root,p,moved):
    old=f.CPU(core(root,"x64","dll"),moved)
    test=f.CPU(p,moved)
    # Replay the AMD64 driver failure through an incomplete cache entry.
    record=test.mem+0x2000
    for c in (old,test):
        check(c.call(0x141b60,0,0)==0,"absent cache")
        c.w(record,pack("<QQ",0xabcd,0))
    old.prepare(0,record)
    check(old.run(0x141b60,0x141b85)==old.base+0x141b85 and old.rr(old.regs[1])==0,"A03 failure not reached")
    check(test.call(0x141b60,0,record)==0,"empty payload")
    def invoke(c,n):
        cap,skip,gap=[c.i(c.base+0x93b060+i*4) for i in range(3)]
        source=c.mem+0x4000
        output=c.mem+0x6000
        result=c.mem+0x9000
        c.w(record+8,pack("<Q",source+0x1800))
        c.w(source+0x17f0,pack("<I4xQ",n,source))
        c.w(source,bytes(range(256))*16)
        c.w(output-16,b"\x9b"*(cap+32))
        c.w(c.base+0x989850,pack("<QQ",output,result))
        c.w(c.base+0x7dc8f0,b"\xc3")
        calls=[]
        def copy(u,a,z,d):
            dst,src,count=[c.rr(reg) for reg in c.regs[:3]]
            calls.append((dst,src,count))
            c.w(dst,c.r(src,count))
            c.rw(c.ax,dst)
        h=c.u.hook_add(uc.UC_HOOK_CODE,copy,begin=c.base+0x7dc8f0,end=c.base+0x7dc8f0)
        value=c.call(0x141b60,0,record)
        c.u.hook_del(h)
        ok=n<=cap-2*gap-skip
        check(value==(result if ok else 0) and len(calls)==(2 if ok else 0),"native size checks")
        if ok:check(calls[0]==(output+skip,source,n) and calls[1]==(output+skip+n,output+cap-gap,gap),"native copies")
        check(c.r(output-16,16)==c.r(output+cap,16)==b"\x9b"*16,"bounds")
        return value,calls,c.r(output,cap)
    sizes=[0,1,127,0x757,0x758,0x759,0x75a,0x1000,0xffffffff]
    for n in sizes:check(invoke(old,n)==invoke(test,n),"stock program changed")
    return {"reproduced_null":True,"empty_result":0,"stock_cases":len(sizes)}

def xpdm(root,files,moved):
    c=display.make(files["nv4_disp.dll"],moved,"built")
    t=display.make(core(root,"target","dll"),moved,"target")
    prod=display.producer(c)
    count=0
    for mask in range(0,1<<32,1<<19):
        a,b=([display.choose(u,mask,z) for z in (True,False)] for u in (c,t))
        check(a==b and (not mask&0x80000 or a==[0x9870,0x927c]),("class",mask,a,b))
        count+=1
    return dict(masks=count,producer=prod,shader=shader_records(root,files["nv4_disp.dll"],moved))

def opengl(files,moved):
    detail={}
    for kind in ["native","wow"]:
        _,name,_,stock,a,b,off,search=icd.ICDS[kind]
        p=files[name]
        c=f.CPU(p,moved)
        c.sites=[a,b]
        c.off=off
        c.stock=stock
        for site in c.sites:
            call=site+(16 if c.wide else 8)
            check(p.raw(call,5)==b"\xe8"+pack("<i",search-call-5),"search owner")
        for bits in range(4096):
            values=[x for i,x in enumerate(reversed(icd.ORDER)) if bits&(1<<i)]
            want=next((x for x in icd.ORDER if x in values),0)
            for idx in (0,1):
                got=icd.query(c,idx,values)
                check(got==want,("ICD",name,bits,idx,got,want))
        for vec in [[0xdead],[0x5070,0x9870,0x9870,0x9770],[0xdead]*4095+[0x9870]]:
            for idx in (0,1):
                check(icd.query(c,idx,vec)==next((x for x in icd.ORDER if x in vec),0),"ICD edge")
        c.stop_at([x+(16 if c.wide else 8) for x in c.sites])
        c.u.ctl_flush_tb()
        for n,null in [(0,False),(-1,False),(4097,False),(1,True),(1,False),(4096,False)]:
            for idx in (0,1):
                total=icd.query(c,idx,[0x9870]+[0]*4095,n=n,null=null,stop_before=True)
                check(total==(12 if 0<n<=4096 and not null else 11),"ICD input")
        detail[kind]=dict(sets_per_site=4096,extra_per_site=9,sites=2)
    return detail

def api(root,files,moved):
    ref=PE(member(root,"target","nvapi.dll"))
    check(ref.sha==version.PINS["target"][2],"target nvapi")
    cpus=[version.Version(n,p,moved) for n,p in [("target",ref),("native",files["nvapi64.dll"]),("wow",files["nvapi.dll"])]]
    for c in cpus:
        for ready,present in product((0,1),repeat=2):c.branch(ready,present,38269)
    early=[(*a,-1,36881) for a in product((0,1),(0,1),(0,0x1008b,0x1008c,0x2008c),(0,1),(0,1)) if (not a[0] or not a[1] or a[2]!=0x1008c or not a[4])]
    valid=[(1,1,0x1008c,h,1,st,v) for h,st,v in product((0,1),(0,1,-1,-4,-5,-6,-8,-9,-14,-100,0x80000000,0x7fffffff),(0,1,36880,36881,36882,38269,0x10009011,0xffffffff))]
    for case in early+valid:
        a,b,c=[u.public(*case,True) for u in cpus]
        check(a==b==c,("public version",case))
    return dict(system_cases=4,display_cases=len(early+valid))

def verify(root,path,parts):
    log=json.loads((path/"changes.json").read_text())
    expected_pins=dict(PINS)
    if log["scope"]=="desktop" and set(parts)-{"mini"}:
        import compute
        for base,(a,b,sp,wp,np,tp) in compute.PINS.items():
            expected_pins[base+"32.dll"]=wp
            expected_pins[base+"64.dll"]=np
        check(set(log["files"])==set(expected_pins),"missing desktop module")
    files={}
    result={"scope":log["scope"],"method":"Unicorn on the persisted PE files, selected external calls simulated. No GPU or OS execution.","files":{},"runs":[]}
    for name,m in log["files"].items():
        p=PE((path/name).read_bytes())
        check(p.sha==m["sha256"] and m["stock"]==expected_pins[name],"hash "+name)
        off=p.num(60)+24+64
        check(p.num(off)==checksum(p.b,off) and p.dirs[4]==(0,0),"checksum or certificate")
        for section,r,n,o,vs,flags in p.sections:
            if section.startswith(".x64"):
                check(not flags&0x02000000 and bool(flags&0x20000000)==(section==".x64tx")
                      and bool(flags&0x80000000)==(section==".x64rw"),"new permissions")
                if name.startswith("nv4"):check(flags&0x08000000,"nonresident")
        files[name]=p
        result["files"][name]=p.sha
    stage=log["scope"]
    for moved in [False,True]:
        row={"rebased":moved}
        for key in parts:
            if key=="mini":
                out=module(root,stage,log["files"]["nv4_mini.sys"],core(root,"target","sys"),core(root,"x64","sys"),files["nv4_mini.sys"],moved)
            elif key=="display":
                out=xpdm(root,files,moved)
                if stage=="desktop":
                    import dp_cases
                    out["displayport"]=dp_cases.handshake(files["nv4_mini.sys"],files["nv4_disp.dll"],moved)
                    out["displayport"].update(dp_cases.maintenance(files["nv4_disp.dll"],moved))
                    import eld_cases
                    out["eld"]=eld_cases.check_eld(files["nv4_disp.dll"],moved)
                    import hdmi_cases
                    out["hdmi"]=hdmi_cases.handshake(files["nv4_mini.sys"],files["nv4_disp.dll"],moved,
                        log["files"]["nv4_mini.sys"])
                    import profile_cases
                    out["profile"]=profile_cases.compare(core(root,"x64","dll"),files["nv4_disp.dll"],moved)
            elif key=="ogl":out=opengl(files,moved)
            elif key=="api":
                out=api(root,files,moved)
                if stage=="desktop":
                    import nvapi_cases
                    out["policy"]=nvapi_cases.compare(PE(member(root,"target","nvapi.dll")),
                        files["nvapi64.dll"],files["nvapi.dll"],moved)
            else:raise ValueError(key)
            row[key]=out
            print("moved" if moved else "preferred",key,"PASS",flush=True)
        result["runs"].append(row)
    if stage=="desktop" and set(parts)-{"mini"}:
        result["compute"]=compute.validate(root,path)
        print("GPU compute AMD64 and WOW64 PASS",flush=True)
    return result
if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("root",type=Path)
    ap.add_argument("path",type=Path)
    ap.add_argument("--parts",nargs="+",default=["mini","display","ogl","api"])
    ap.add_argument("--log",type=Path)
    a=ap.parse_args()
    result=verify(a.root,a.path,a.parts)
    if a.log:a.log.write_text(json.dumps(result,indent=2)+"\n")
