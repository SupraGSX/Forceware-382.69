"""Build native and WOW64 Pascal XPDM engineering modules. Inputs remain read-only."""
import json, argparse, datetime, os
from pathlib import Path
from struct import pack
from images import core, check, PE, digest, member, HASHES
from pebuild import Editor, u32, i32, assemble, timestamp
import unwind
RECIPES=Path(__file__).resolve().parents[1]/"recipes"
PINS={**HASHES["x64"],
 "nvapi64.dll":"98523ef6e9939d411d02f935aa1a336b87764dcd0f19b88737e201e5ccbf20a4",
 "nvapi.dll":"774a186adde30ff42c725ee7122f92212d9c501433587e44a4f93b996cdeac00",
 "nvoglnt.dll":"6efdf5011f4f2d942baf2899bc96851a2df3fb6f57518121659d3dbde54d66ae",
 "nvogl32.dll":"022ff0ed2ae7defabe1a06f14577d1b3892a0dcffdf7c25e8ab31b613ef8f0d3"}
STAGES={"ti":(2,), "early":(2,4,6),"desktop":(2,4,6,7,8)}
def recipe(n):return json.loads((RECIPES/(n+".json")).read_text())
def q(x):return pack("<Q",x)
def monitor(e):
    import coff
    src=Path(__file__).resolve().parent/"c"
    sources={"edid-timings-convert.c":"fb08fc54ce44dd09806dc26ae031f0409de515e05eac025df1642964ee8eec11",
             "edid-timings-extend.c":"06a8f1d73d5985195e6492df0628599c10d4d56c06508be0c6f943dec4671bd8"}
    for name,pin in sources.items():check(digest((src/name).read_bytes())==pin,"timing source")
    # Native XP imports ExFreePool and ExAllocatePoolWithTag.
    check(e.p.raw(0x37fd2,12)==bytes.fromhex("ff2538854f00ff252a854f00"),"allocation thunks")
    check(e.p.raw(0x27d0c,6)==bytes.fromhex("89afb82d0000") and e.p.raw(0x27d1e,6)==bytes.fromhex("41b804150000"),"primary timing row area")
    native=dict(nativePrimary644=0x50c410,nativeTiming643=0x50f2a0,nativeParse644=0x35b0,alloc644=0x37fd8,free644=0x37fd2)
    helpers=coff.link(e,"edid",sources,native)
    e.hook(0x27d12,"e8f9464e00",helpers["extend644"],"11-9 bounded primary EDID enumeration",True)
def func(e,key,mode,alloc=0,pushes=(),chain=None,**kw):
    x=e.here(code=True)
    b=assemble("gp.asm",DEST=x,ROUTINE=mode,**kw)
    return e.fn(key,b,alloc,pushes,chain)

def names(e,stage):
    p=e.p
    table=bytearray(p.raw(0x854070,640*24))
    rows=recipe("names")
    chosen=[]
    for row in rows:
        d=int(row["dev"],16)
        if stage=="ti" and d!=0x1b06:continue
        if stage=="early" and (d>=0x1c80):continue
        sub=int(row["sub"],16)
        key=pack("<HH4x",d,sub)
        pos=row["row"]*24 if row["row"]<640 else len(table)
        if pos==len(table):table.extend(key+bytes(16))
        check(table[pos:pos+4]==key[:4],"RM key")
        pts=[p.base+e.put(f"product.{d:x}.{j}",s.encode("ascii")+b"\0",1) for j,s in enumerate(row["names"])]
        table[pos+8:pos+24]=pack("<QQ",*pts)
        chosen.append(hex(d))
    n=len(table)//24
    dest=e.put("rm.products",table,pointers=[i for i in range(0,len(table),8) if i%24])
    for site,field in {0x15abc2:0,0x15ac23:2,0x15ac6a:8,0x15acb2:2,0x15acf4:16}.items():
        check(p.raw(site,3)==b"\x48\x8d\x05","name reference")
        e.rip(site+3,0x854070+field,dest+field,"RM product lookup")
    for site in [0x15abdf,0x15ac50,0x15acde]:e.edit(site,u32(640),u32(n),"RM row count")
    e.notices["names"]={"total":n,"changed":chosen}

def mini(e,src,stage):
    p=e.p
    dies=STAGES[stage]
    mask=sum(1<<d for d in dies)
    names(e,stage)
    # Follow the public RM string only. Build provenance, including the
    # adjacent DVS tag, and the signed COPP certificate remain as shipped.
    if stage=="desktop":
        label=src.raw(0x874910,7)
        check(label==b"382.69\0","unexpected reference RM label")
        e.edit(0x51dd70,b"368.81\0",label,"public RM release string")
    ref=recipe("providers")["results"]["target"]["dies"]
    def copy(label,row):
        b=src.raw(int(row['rva'],16),row['size'])
        check(digest(b)==row["sha256"] and not row.get("flags",0),"unverified resource "+label)
        return e.put("payload."+label,b,64)
    parts=[f"secure[{i}]" for i in range(26,37,2)]+[f"signed_sec2[{i}]" for i in range(35,38)]
    getters=[]
    for key in parts:
        row=ref["GP102"]["getters"][key]["resource"]
        check(all(ref[f"GP10{d}"]["getters"][key]["resource"]["sha256"]==row["sha256"] for d in dies if d<7),"shared data")
        data=copy(key,row)
        ptr=e.put("descriptor."+key,pack("<I4xQI4x",row["size"],p.base+data,0),16,pointers=[8])
        fn=func(e,"getter."+key,1,INPUT=ptr)
        if getters:check(fn==getters[-1]+16,"getter step")
        getters.append(fn)
    for die in dies:
        if die>=7:continue
        table={2:0x837f50,4:0x8381e0,6:0x838470}[die]
        for key,idx,off,step,num,slot,orig in [
          ("secure",0,0xd0,16,6,0,0xdbe20 if die==4 else 0xdbe40),
          ("signed_sec2",6,0x118,8,3,0x208,0xe09e0)]:
            name=f"gp10{die}."+key
            fn=func(e,name,2,40,ORIG=orig,DIE=die,SLOTS=num,START=off,STRIDE=step,GET=getters[idx])
            e.ref(table+slot,orig,fn,"native registration "+name)
    refs=ref["GP102"]["vpr"]["nonzero"]
    vprs=[p.base+copy(f"vpr.{i}",row) for i,row in enumerate(refs)]
    # At 37C36B the native loader writes the selected 16-byte signature
    # into the working image. Keep metadata and pristine input immutable.
    template=src.raw(int(refs[0]["rva"],16),refs[0]["size"])
    check(len(template)==0xd00 and src.num(int(refs[4]["rva"],16))==0xc00,"VPR image")
    vprs[0]=p.base+e.working("vpr.image",template,4096)
    table=e.put("vpr.pointers",pack("<6Q",*vprs),pointers=range(0,48,8))
    fn=func(e,"vpr.select",3,56,INPUT=table,ALLOW=mask)
    check(p.raw(0xcb12f,3)==bytes.fromhex("488d05"),"VPR selector")
    e.rip(0xcb132,0x329480,fn,"VPR callback")
    extra={}
    if stage=="desktop":
        import late
        extra["LATE_GET"]=late.register(e,src,ref)
    fn=func(e,"sec2.wpr",4,120,ALLOW=mask,**extra)
    e.hook(0x37e03a,"e8a190ccff",fn,"SEC2 final boot descriptor copy",True)
    worker=func(e,"vfe.owned",6,32,(3,6,7))
    choice=func(e,"vfe.choose",5,ALLOW=mask,INPUT=worker)
    e.hook(0x3d8112,"488d1537ffffff",choice,"VFE callback selection",True)
    if stage=="desktop":
        import pmgr
        monitor(e)
        policy_api=pmgr.install(e,extra["LATE_GET"])
        import scale,dp
        dp.mini(e,src,scale.install(e))
        import audio_port,hdmi
        hdmi.mini(e,audio_port.mini(e))
        import ddr4
        ddr4.install(e)
        import dpu
        dpu.install(e,extra["LATE_GET"])
        import boot391
        statuses=boot391.install(e,extra["LATE_GET"],src)
        import surface391
        surfaces=surface391.install(e,extra["LATE_GET"])
        import rpc391
        rpc_api=rpc391.install(e,extra["LATE_GET"],statuses)
        import pmu_wait
        pmu_wait.install(e,extra["LATE_GET"])
        import lifecycle
        lifecycle.install(e,extra["LATE_GET"])
        import pg391
        pg391.install(e,extra["LATE_GET"])
        import counters391
        counters391.install(e,rpc_api)
        import perf391
        perf391.install(e,rpc_api,surfaces)
        import board391
        board_entries=board391.install(e,rpc_api,surfaces)
        import plan391
        plan391.install(e,extra["LATE_GET"])
        import rom391
        rom391.install(e,rpc_api)
        import fan391
        fan391.install(e,rpc_api,surfaces)
        import pmgr391
        pmgr391.install(e,rpc_api)
        pmgr391.tables(e,rpc_api,policy_api,surfaces)
        import chip391
        chip391.install(e,extra["LATE_GET"])
        import effective391
        effective391.install(e,extra["LATE_GET"])

def display(e):
    fn=func(e,"root",7,chain=0xcf050)
    e.hook(0xcf050,"8bc2c1e815",fn,"Pascal root class")
    e.edit(0xd1bc6,bytes.fromhex("f7c200006000"),bytes.fromhex("f7c200006800"),"Pascal display channel")
    # 141A80 rejects a missing payload at +8 but the consuming routine can
    # be passed the cached record anyway. Follow its native no-record return.
    site=0x141b70
    check(e.p.raw(site-7,7)==bytes.fromhex("33c04883c428c3"),"missing no-record exit")
    check(e.p.raw(0x141b34,7)==bytes.fromhex("4883780800740a"),"record semantics")
    check(e.p.raw(0x141b85,4)==bytes.fromhex("448b42f0"),"native payload header")
    fn=func(e,"shader.payload",8)
    e.edit(site,bytes.fromhex("8b0dea947f00488b5208"),
           b"\xe8"+i32(fn-site-5)+b"\x74\xf2\x90\x90\x90","respect empty compiled program")

def api(e):
    wide=e.p.ptr==8
    addr=0x1a8940 if wide else 0x184b8e
    check(e.p.raw(addr-2,2)==(b"\xc7\x03" if wide else b"\xc7\x07"),"public number")
    e.edit(addr,u32(36881),u32(38269),"public driver version")
    b=assemble("api.asm",WIDE=int(wide),DEST=e.here(code=True))
    fn=e.fn("display.version",b)
    if wide:
        site=0x975b2
        e.edit(site,bytes.fromhex("8bd8488d4c2428"),b"\xe8"+i32(fn-site-5)+b"\x8b\xd8","NVAPI display result")
    else:e.hook(0x87cb9,"8bc68b4df4",fn,"NVAPI display result")

def ogl(e):
    p=e.p
    wide=p.ptr==8
    array,a,b=(0x187ab98,0xed408c,0xed4285) if wide else (0x10052b4,0x99aab9,0x99a23b)
    order=(0x9870,0x9770,0x9570,0x9470,0x9270,0x9170,0x9070,0x8570,0x8370,0x8870,0x8270,0x5070)
    check(p.raw(array,44)==pack("<11I",*order[1:]),"ICD class priority")
    for site,label in [(a,"create"),(b,"release")]:
        code=assemble("ogl.asm",WIDE=int(wide),SITE=site,STOCK=array,DEST=e.here(code=True))
        check(code.endswith(pack("<12I",*order)),"new class list")
        fn=e.fn("icd."+label,code)
        if wide:old=b"\x48\x8d\x15"+i32(array-site-7)+b"\x41\xb8"+u32(11)
        else:
            e.unrelocate(site+3)
            old=b"\x6a\x0b\x68"+u32(p.base+array)
        e.hook(site,old,fn,"OpenGL "+label,wide)

def build(root,out,day,stage,only=()):
    src=core(root,"target","sys")
    out=Path(out)
    out.mkdir(parents=True,exist_ok=True)
    log=dict(date=day.isoformat(),scope=stage,reference_sys=src.sha,release="382.69-2026-11-09",files={})
    for name,pin in PINS.items():
        if only and name not in only:continue
        p=PE(member(root,"x64",name))
        ed=Editor(name,p,pin,day,tx_size=(98304 if name=="nv4_mini.sys" else 65536) if stage=="desktop" and name.startswith("nv4") else 4096,
                  work_size=(8192 if stage=="desktop" else 4096) if name=="nv4_mini.sys" else 0)
        if name=="nv4_mini.sys":mini(ed,src,stage)
        if name=="nv4_disp.dll":
            display(ed)
            if stage=="desktop":
                import dp, audio_port, hdmi
                audio_port.display(ed,dp.display(ed))
                hdmi.display(ed)
                import profile_pool
                profile_pool.install(ed)
        if name.startswith("nvogl"):ogl(ed)
        if name.startswith("nvapi"):
            api(ed)
            if stage=="desktop":
                import nvpolicy
                nvpolicy.install(ed,root)
        ed.versions()
        final,meta=ed.finish()
        if final.ptr==8:meta["validation"]=unwind.inspect(final,name)
        else:
            for base in [p.base,0x12000000]:
                image=final.image(base)
                check(len(image)==final.size,"WOW64 image")
        path=out/name
        path.write_bytes(final.b)
        os.utime(path,(timestamp(day),)*2)
        check(digest(path.read_bytes())==final.sha,"written file")
        log["files"][name]=meta
        print(name,final.sha,len(final.b),flush=True)
    if stage=="desktop" and not only:
        import compute_port
        log["files"].update(compute_port.build(root,out,day))
    (out/"changes.json").write_text(json.dumps(log,indent=2,sort_keys=True)+"\n")
    return log

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("root",type=Path)
    ap.add_argument("out",type=Path)
    ap.add_argument("--date",default="2026-12-14",type=datetime.date.fromisoformat)
    ap.add_argument("--stage",choices=list(STAGES),default="ti")
    ap.add_argument("--only",nargs="+",choices=list(PINS))
    a=ap.parse_args()
    build(a.root,a.out,a.date,a.stage,a.only)
