"""Compare static linkage with NVIDIA's XP x64 package for all rebuilt PEs.

Verifies the public import and export records, IAT destinations, optional
delayed imports, startup RVAs and subsystem values. Functions reached through
private dispatch tables are checked separately in the CPU and guest tests.
"""
from pathlib import Path
from struct import unpack
import json
from images import PE,member,digest,check

def name(p,address):
    at=p.off(address)
    return p.b[at:p.b.index(0,at,min(at+4096,len(p.b)))].decode('ascii')

def thunks(p,at,iat,module,relative):
    if not at:return []
    out=[]
    high=1<<(8*p.ptr-1)
    for i in range(65536):
        v=p.num(at+i*p.ptr,p.fm)
        if v==0:return out
        key=v&0xffff if v&high else name(p,(v if relative else v-p.base)+2)
        out.append((module,key,iat+i*p.ptr))
    raise ValueError("invalid thunk list")

def imports(p,delay=False):
    r,size=p.dirs[13 if delay else 1]
    if not r:return []
    stride=32 if delay else 20
    out=[]
    for pos in range(r,r+size,stride):
        if delay:
            attrs,handle,_,iat,lookup,_,_,_=unpack("<8I",p.raw(pos,stride))
            if not handle:return out
            check(attrs in (0,1),"delay attributes")
            adjust=0 if attrs==1 else p.base
            library=name(p,handle-adjust)
            out+=thunks(p,lookup-adjust,iat-adjust,library,attrs==1)
        else:
            lookup,_,_,handle,iat=unpack("<5I",p.raw(pos,stride))
            if not handle:return out
            out+=thunks(p,lookup or iat,iat,name(p,handle),True)
    raise ValueError("missing import terminator")

def exports(p):
    r,size=p.dirs[0]
    if not r:return {}
    f=p.raw(r+12,28)
    _,ordinal,entries,names,start,strings,indices=unpack("<7I",f)
    result={}
    for i in range(entries):
        address=p.num(start+4*i)
        if address:result[ordinal+i]=name(p,address) if r<=address<r+size else address
    for i in range(names):
        pointer=p.num(strings+4*i)
        number=p.num(indices+2*i,"<H")+ordinal
        check(number in result,"unassigned export")
        result[name(p,pointer)]=result[number]
    return result

def information(p):
    opt=p.num(60)+24
    headers=(p.ptr,p.base,p.num(opt+16),p.raw(opt+40,12).hex(),p.raw(opt+68,4).hex())
    other=[]
    for i in (0,1,6,7,8,9,10,11,12,13,14,15):
        r,n=p.dirs[i]
        raw=p.raw(r,n) if r and n else b''
        other.append((i,r,n,digest(raw)))
    return headers,imports(p),imports(p,True),list(exports(p).items()),other

def compare(stock,new):
    first=information(stock)
    second=information(new)
    for label,a,b in zip(("entry/versions","imports","delay imports","exports","other directories"),first,second):
        check(a==b,"interface change "+label)
    headers,normal,lazy,exposed,other=first
    return dict(machine_bits=stock.ptr*8,entry_rva=hex(headers[2]),imports=len(normal),
                delayed_imports=len(lazy),export_ordinals=sum(isinstance(j,int) for j,k in exposed),
                export_names=sum(isinstance(j,str) for j,k in exposed),
                abi_sha256=digest(json.dumps(first,separators=(",",":")).encode("ascii")),
                stock=stock.sha,rebuilt=new.sha)

def emit(root,core,extra,path):
    core_log=json.loads((core/"changes.json").read_bytes())["files"]
    extra_log=json.loads((extra/"components.json").read_bytes())
    modules=json.loads((Path(__file__).resolve().parents[1]/"recipes/delivery.json").read_bytes())["modules"]
    check(len(core_log)==10 and len(extra_log)==len(modules)==59,"image coverage")
    stats={}
    for key,record in sorted({**core_log,**extra_log}.items()):
        native=key in core_log or modules[key]["group"]=="Outer"
        source=member(root,"x64",key) if native else (root/"x64-cpl"/key).read_bytes()
        built=((core if key in core_log else extra)/key).read_bytes()
        check(digest(source)==record["stock"] and digest(built)==record["sha256"],key)
        stats[key]=compare(PE(source),PE(built))
    total={key:sum(row[key] for row in stats.values()) for key in ("imports","delayed_imports","export_ordinals","export_names")}
    total["files"]=len(stats)
    total["AMD64"]=sum(v["machine_bits"]==64 for v in stats.values())
    total["x86"]=len(stats)-total["AMD64"]
    path.write_text(json.dumps(dict(totals=total,modules=stats),indent=2,sort_keys=True)+"\n")
    print("All loader interfaces match the 368.81 XP x64 base",total,flush=True)
