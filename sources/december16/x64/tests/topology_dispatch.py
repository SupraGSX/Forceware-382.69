"""Exercise the unchanged viewTopologyPage selector and locate the Vista-only call.

Runs just the AMD64 route from the link comparison to the chosen CLSID.
GetVersionExW, the secondary option and string comparison are fixtures.
The physical XP test opens the page separately. No COM server is run here.
"""
from itertools import product
import json
from struct import pack
from uuid import UUID
from dp_cases import Local
from images import check,PE
from interfaces import imports
from unicorn.x86_const import UC_X86_REG_RDX

CLASSES={"TopologyViewerEx":"D474EBC0-2851-4389-893D-030D2B6BCED1",
         "TopologyViewerVista":"54CEE07E-E1C8-45DB-B550-417E75C4CA58"}

def route(p,relocated):
    check(("KERNEL32.dll","GetVersionExW",0x3107f8) in imports(p),"version import")
    check(("KERNEL32.dll","lstrcmpW",0x310910) in imports(p),"command import")
    c=Local(p,relocated)
    arg=c.mem+0x8100
    cmd="viewTopologyPage\0".encode("utf-16le")
    c.w(arg,cmd)
    def comparison(x,y):
        check(x==arg and c.r(x,len(cmd))==c.r(y,len(cmd))==cmd,"viewTopologyPage")
        trace.append("compare")
        return 0
    def version(x):
        check(c.i(x)==0x114,"OSVERSIONINFOW")
        trace.append("version")
        c.w(x+4,pack("<4I",major,minor,build,2)+bytes(256))
        return 1
    def setting():
        trace.append("option")
        return enabled
    c.import_call(0x310910,0,comparison,2)
    c.import_call(0x3107f8,1,version,1)
    c.hook(0x590c0,setting,0)
    rows=[]
    for (major,minor,build),enabled in product(((5,1,2600),(5,2,3790),(6,0,6000),(6,1,7601)),(0,1)):
        trace=[]
        c.frame(rdi=arg)
        c.step(0x9697a,0x969f4)
        target=UUID(bytes_le=c.r(c.rr(UC_X86_REG_RDX),16))
        want="TopologyViewerVista" if major>=6 and enabled else "TopologyViewerEx"
        check(str(target).upper()==CLASSES[want],"wrong page identifier")
        check(trace==["compare","version"]+(["option"] if major>=6 else []),"wrong path")
        rows.append(dict(nt="%d.%d.%d"%(major,minor,build),secondary_option=enabled,
                         option_consulted="option" in trace,selected=want))
    return rows

def owner(ws):
    for key,at in (("TopologyViewerEx",0x4bd260),("TopologyViewerVista",0x4b9730)):
        raw=ws.num(at,"<Q")-ws.base
        check(ws.raw(raw,16)==UUID(CLASSES[key]).bytes_le,"registration ID")
        name="ForceRemove {%s} = s '%s Class'"%(CLASSES[key],key)
        check(name.encode("ascii") in ws.b,"page registration")
    check(("COMCTL32.dll",345,0x4cc930) in imports(ws,True),"delay import")
    def dest(x,op):
        code=bytes.fromhex(op)
        check(ws.raw(x,len(code))==code,"dispatch instruction")
        return x+len(code)+4+ws.num(x+len(code),"<i")
    check(dest(0x124269,"ff15")==dest(0x185de8,"488d05")==0x4cc930,"optional call")
    for call,fn in ((0x1245e9,0x124458),(0x1244df,0x12430c),(0x1243ea,0x1240ec)):
        check(dest(call,"e8")==fn,"viewer path")
    for table in (0x394aa8,0x394df0):
        check(ws.num(table,"<Q")==ws.base+0x124550,"handler")
        loc=ws.num(table-8,"<Q")-ws.base
        check(ws.num(loc)==1 and ws.num(loc+20)==loc,"type information")
        type_name=ws.string(ws.num(loc+12)+16)
        check(b"VCTopologyViewerVista@TopologyViewer@UI@Nvidia@@" in type_name,"Vista class")

def emit(root,extra,output):
    data={}
    for variant,folder in (("stock",root/"x64-cpl"),("rebuilt",extra)):
        ds=PE((folder/"nvDispS.dll").read_bytes())
        ws=PE((folder/"nvWsS.dll").read_bytes())
        owner(ws)
        rows=route(ds,False)
        check(route(ds,True)==rows,"rebased page decision")
        data[variant]={"nvDispS.dll":ds.sha,"nvWsS.dll":ws.sha,"tests":rows}
    check(data["stock"]["tests"]==data["rebuilt"]["tests"],"routing changed")
    data.update(classes=CLASSES,load_addresses=["preferred","relocated"],
                delay_import={"library":"COMCTL32.dll","ordinal":345,"iat":"0x4cc930",
                              "call":"0x124269","handler":"0x124550","class_name":"TopologyViewerVista"})
    output.write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")
    print("XP viewTopologyPage selects TopologyViewerEx at both addresses in stock and E32",flush=True)
