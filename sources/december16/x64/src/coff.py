"""Link freestanding Windows AMD64 COFF objects into the checked XP image.

Only REL32 and image-relative 32-bit metadata are accepted. Code and read-only
data are separate. No CRT, writable globals, imports or dynamic dependencies.
The compiler's .pdata is merged with the XP runtime table. Its unwind bytes
are copied into non-discardable read-only storage.
"""
from pathlib import Path
from struct import unpack_from,iter_unpack,pack
import os,subprocess,tempfile
from images import check,digest
from pebuild import up,i32,u32

FLAGS=("-Os -std=gnu11 -m64 -ffreestanding -mcmodel=small -mgeneral-regs-only "
       "-mno-red-zone -fasynchronous-unwind-tables -fno-builtin -fno-ident "
       "-fno-strict-aliasing -fno-stack-protector -fno-jump-tables "
       "-fno-tree-switch-conversion -fno-tree-loop-distribute-patterns "
       "-fno-reorder-blocks-and-partition "
       "-Werror=pointer-to-int-cast -Werror=int-to-pointer-cast "
       "-Werror=implicit-function-declaration -Werror=incompatible-pointer-types "
       "-Werror=return-type").split()

class Object:
    def __init__(self,stem,b):
        self.stem=stem
        arch,count,stamp,sym,n,extra,flags=unpack_from("<HHIIIHH",b)
        check(arch==0x8664 and extra==0 and count>=1,"AMD64 COFF input")
        strings=sym+n*18
        size=unpack_from("<I",b,strings)[0]
        check(strings+size<=len(b),"invalid object string table")
        def name(s):
            index=None
            if s.startswith(b'/'):index=int(s[1:].rstrip(b'\0'))
            elif s[:4]==bytes(4):index=unpack_from("<I",s,4)[0]
            if index is not None:
                check(4<=index<size,"bad COFF string")
                s=b[strings+index:b.index(b'\0',strings+index,strings+size)]
            return s.rstrip(b"\0").decode("ascii")
        self.sections={}
        self.slots={}
        for k in range(count):
            label,addr,rva,length,off,rel,ln,num,lc,flags=unpack_from("<8sIIIIIIHHI",b,20+k*40)
            key=name(label)
            self.slots[k+1]=key
            if not length:continue
            check(key in [".text",".xdata",".pdata",".rdata"] or key.startswith(".rdata$"),"unsupported COFF payload "+key)
            check(key not in self.sections and length+off<=len(b) and off>0 and num<65535,"section layout")
            check(not(flags&0x80000000),"unexpected writable section "+key)
            align=1<<max(0,((flags>>20)&15)-1)
            check(align<=64,"large section alignment")
            links=list(iter_unpack("<IIH",b[rel:rel+10*num]))
            check(len(links)==num,"COFF fixups")
            self.sections[key]=dict(name=key,code=key==".text",align=align,buf=bytearray(b[off:off+length]),relocs=links)
        self.symbols={}
        k=0
        while k<n:
            s,value,section,kind,bind,aux=unpack_from("<8sIhHBB",b,sym+k*18)
            if section>=0:self.symbols[k]=(name(s),value,section,bind)
            k+=1+aux
        check(k==n,"symbol record")
    def address(self,idx,globals):
        s,val,slot,bind=self.symbols[idx]
        if not slot:
            check(s in globals and not val,"unresolved external "+s)
            return globals[s]
        sec=self.sections[self.slots[slot]]
        check(0<=val<=len(sec["buf"]),"symbol outside section")
        return sec["rva"]+val

def compile_objects(sources,defs):
    cc=os.environ.get("XP64_CC","x86_64-w64-mingw32-gcc-win32")
    prefix=["-B"+str(Path(cc).parent)+"/"] if Path(cc).is_absolute() else []
    check(subprocess.check_output([cc,"-dumpmachine"],text=True).strip()=="x86_64-w64-mingw32","compiler target")
    for path in sources:
        with tempfile.TemporaryDirectory() as work:
            output=Path(work)/"code.obj"
            command=[cc,*prefix,*FLAGS,*["-D"+k+"="+str(v) for k,v in defs.items()],"-c",str(path),"-o",str(output)]
            subprocess.run(command,check=True)
            stem=path.stem if path.parent.name=="c" else path.parent.name+"."+path.stem
            yield Object(stem,output.read_bytes())

def link(e,group,files,externals,**defs):
    sources=[Path(__file__).resolve().with_name("c")/name for name in files]
    objects=list(compile_objects(sources,defs))
    positions={kind:e.here(1,code=kind) for kind in [True,False]}
    addresses=dict(externals)
    for obj in objects:
        for s in obj.sections.values():
            if s["name"]==".pdata":
                s["rva"]=0
                continue
            kind=s["code"]
            pos=up(positions[kind],s["align"])
            s["rva"]=pos
            positions[kind]=pos+len(s["buf"])
        for i,(name,v,section,bind) in obj.symbols.items():
            if bind==2 and section:
                check(name not in addresses,"duplicate export "+name)
                addresses[name]=obj.address(i,addresses)
    hits={}
    headers=0
    for obj in objects:
        for s in obj.sections.values():
            data=s["buf"]
            used=set()
            for offset,idx,kind in s["relocs"]:
                check(0<=offset<=len(data)-4 and all(k not in used for k in range(offset,offset+4)),"COFF bounds")
                used.update(range(offset,offset+4))
                target=obj.address(idx,addresses)
                prior=unpack_from("<i",data,offset)[0]
                if kind==4 and s["name"]!=".pdata":
                    value=i32(prior+target-s["rva"]-offset-4)
                elif kind==3 and s["name"]==".pdata":
                    value=u32(prior+target)
                else:raise ValueError(("unsupported COFF relocation",obj.stem,s["name"],kind))
                data[offset:offset+4]=value
                symbol=obj.symbols[idx][0]
                if symbol in externals:hits[symbol]=hits.get(symbol,0)+1
            if s["name"]==".pdata":
                check(len(used)==len(data),"incomplete unwind fixup")
                text=obj.sections[".text"]
                unwind=obj.sections[".xdata"]
                for a,b,x in iter_unpack("<III",data):
                    check(text["rva"]<=a<b<=text["rva"]+len(text["buf"]),"function range")
                    i=x-unwind["rva"]
                    check(0<=i<=len(unwind["buf"])-4 and x%4==0 and unwind["buf"][i]==1,"C unwind metadata")
                    e.rf.append((a,b,x))
                    headers+=1
            else:
                pos=e.put(group+"."+obj.stem+s["name"],bytes(data),s["align"],code=s["code"])
                check(pos==s["rva"],"C placement")
    exports={k:v for k,v in addresses.items() if k not in externals}
    check(headers and exports and hits.keys()==externals.keys(),("COFF linkage",headers,exports,hits.keys()^externals.keys()))
    e.notices.setdefault("c",{})[group]=dict(runtime_entries=headers,exports={k:hex(v) for k,v in exports.items()},
        calls=hits,sources={path.name:digest(path.read_bytes()) for path in sources})
    return exports
