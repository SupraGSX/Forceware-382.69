"""Reconstruct late Pascal objects using native XP AMD64 constructors and 11-9 resources."""
from collections import defaultdict
from struct import pack
import re
from images import check, digest
from pebuild import assemble

ROWS={"secure":0,"pmu":3,"acr":7,"dpu":10,"fecs":18,"gpccs":25,
      "gpu":27,"gr":29,"generic_sec2":47,"signed_pmu":57,"signed_sec2":65}
T4=0x8381e0
T6=0x838470
BORROW_104={0,8,10,50,53,55,57}
ORIGINAL={"secure":0xdbe20,"pmu":0xdc1e0,"acr":0xdc710,"dpu":0xdec80,
          "fecs":0xdedf0,"gpccs":0xdefd0,"gpu":0xcb180,"gr":0xdffe0,
          "generic_sec2":0xe03d0,"signed_pmu":0xe0650,"signed_sec2":0xe09e0}

GP107_ROWS={"bus":4,"clock":8,"perf":50,"power":55}
ORIGINAL.update(bus=0xbd490,clock=0xbefa0,perf=0xd2000,power=0xd2e40)
def mapped_rows(die):
    return {**ROWS,**(GP107_ROWS if die==7 else {"perf":50})}

def compile_method(e,key,which,frame=0,**kw):
    b=assemble("late.asm",WHICH=which,DEST=e.here(code=True),**kw)
    return e.fn("late."+key,b,frame)

def methods(e,src):
    selector=bytes([2,2,4,3,1,4,0,2,1,0,3,2])
    check(src.raw(0xd5aa13,len(selector))==selector,"GP107/8 GPU selectors")
    data=e.put("late.selector",selector)
    return {"gpu":{41:compile_method(e,"gpu.class",2,DATA=data)},
            "gr":{8:compile_method(e,"gr.attribute",3,VALUE1=0x540,VALUE2=0x800),
                  14:compile_method(e,"gr.bundle",4,VALUE1=0x30,VALUE2=0x300),
                  216:compile_method(e,"gr.gfxp",5,40),246:compile_method(e,"gr.caps",6,40)}}

def register(e,src,ref):
    p=e.p
    check(p.raw(0x395500,3)==bytes.fromhex("33c0c3"),"native empty getter")
    resources={}
    profiles=methods(e,src)
    import errata391
    gp107=errata391.install(e)
    import gating391
    gates=gating391.install(e,src)
    profiles["gpu"].update({24:gates["blcg391"],28:gates["slcg391"]})
    def getter(r):
        if r is None:return 0x395500
        k=r["sha256"]
        b=src.raw(int(r["rva"],16),r["size"])
        check(digest(b)==k and r["flags"]==0,"unexpected late resource")
        if k not in resources:
            n="late.fw."+k[:16]
            data=e.put(n+".bytes",b,64)
            where=e.put(n+".desc",pack("<I4xQI4x",len(b),p.base+data,0),16,pointers=[8])
            code=assemble("gp.asm",ROUTINE=1,DEST=e.here(code=True),INPUT=where)
            resources[k]=e.fn(n+".get",code)
        return resources[k]
    def native(base,i):
        a=base+8*i
        check(a in e.reloc and e.reloc[a]==10,"missing native registration relocation")
        fn=p.num(a,"<Q")-p.base
        check(0<fn<p.size,"invalid constructor")
        return fn
    all_tables=[]
    log={}
    for die in (7,8):
        label=f"GP10{die}"
        name="late."+label
        table=[native(T4 if i in BORROW_104 else T6,i) for i in range(82)]
        selected=defaultdict(dict)
        for item,r in sorted(ref[label]["getters"].items()):
            obj,idx=re.fullmatch(r"(\w+)\[(\d+)\]",item).groups()
            check(int(r["slot"],16)==4*int(idx),"reference method numbering")
            selected[obj][int(idx)]=getter(r["resource"])
        check(sum(map(len,selected.values()))==73,"late firmware set")
        for obj,r in profiles.items():
            check(not selected[obj].keys()&r.keys(),"method overlaps firmware")
            selected[obj].update(r)
        if die==7:
            selected["bus"][1]=gp107["bus391_p400"]
            selected["clock"][87]=gp107["devinit391"]
            selected["perf"][17]=gp107["boost391"]
            selected["power"][17]=gp107["monitor391"]
        else:
            selected["perf"][1]=gp107["channel391"]
        check(set(selected)==set(mapped_rows(die)),"object coverage")
        for obj,index in mapped_rows(die).items():
            # The reference FECS, GPCCS and GR adapters call the GP104 constructors
            # even though the registration starts from a GP106 table.
            original=native(T6 if obj in ("gpu","bus") else T4,index)
            check(original==ORIGINAL[obj],"constructor guard "+obj)
            pairs=sorted(selected[obj].items())
            data=b"".join(pack("<II",slot*8,fn) for slot,fn in pairs)
            where=e.put(name+"."+obj+".methods",data,8)
            table[index]=compile_method(e,label+"."+obj,1,40,DIE=die,EARLY=int(obj=='gpu'),ORIG=original,DATA=where,COUNT=len(pairs))
        t=e.put(name+".table",pack("<82Q",*(p.base+x for x in table)),16,pointers=range(0,82*8,8))
        all_tables.append(t)
        log[label]=dict(objects=len(selected),firmware=73,methods=sum(map(len,selected.values())))
    dest=compile_method(e,"register",0,40,FIRST=all_tables[0],SECOND=all_tables[1])
    e.hook(0x455be,"e8bd670900",dest,"late Pascal registration",True)
    e.notices["late"]=dict(tables=log,unique_resources=len(resources))
    # Match the field reached by the actual secure-object constructor. The
    # registration table is passed as the first slot of the family at [r8].
    check(p.raw(0x11a259,16)==bytes.fromhex("488d97a0020000488bcb4c8b0041ff10"),"secure table base")
    check(p.raw(0x37e178,7)==bytes.fromhex("4c8ba9c81f0000"),"secure owner slot")
    keys={ref[d]["getters"]["secure[26]"]["resource"]["sha256"] for d in ("GP107","GP108")}
    check(len(keys)==1,"391 descriptor selection")
    return resources[keys.pop()]
