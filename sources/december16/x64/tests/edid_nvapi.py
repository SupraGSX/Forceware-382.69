"""Compare NvAPI_GPU_GetEDID on a one-bit output mask in all three clients.

The public entry, structure handling and result conversion execute from
each pinned client. The initialized-session check and lower data provider
are controlled. This is separate from the XP miniport and live guest tests.
"""
from itertools import product
from struct import pack
import json
from dp_cases import Local
from nvapi_cases import Policy
from link_cases import cdecl
from interfaces import exports
from images import PE,member,check,digest
from edid_lineage import record

class Client(Local):
    route=Policy.route
    def __init__(self,image,moved,reference):
        super().__init__(image,moved)
        x=0x40 if reference else 0
        lookup=exports(image)["nvapi_QueryInterface"]
        self.entry=cdecl(self,lookup,0x37d32e69)-self.base
        check(self.entry==(0x155200 if self.wide else 0x13d480+x),"public EDID binding")
        self.route(0x1ba840 if self.wide else 0x195d10+x,lambda:1,0)
        self.route(0x1ba8b0 if self.wide else 0x195d60+x,lambda:self.path,0)
        self.route(0x151bd0 if self.wide else 0x13a8b0+x,self.read,5)
        self.buffer=self.mem+0x3000
        self.card=self.mem+0xb00

    def read(self,card,mask,flags,output,bytes_out):
        check((card,mask&0xffffffff,flags,output)==(self.card,self.mask,0,self.buffer+4),"EDID call")
        check(self.i(bytes_out)==256,"provider requested size")
        self.count+=1
        if self.status in (0,-174):
            self.w(output,self.data[:256])
            self.d(bytes_out,len(self.data))
        return self.status&0xffffffff

    def test(self,version,mask,data,status,path):
        size=(260,264,272)[version-1]
        initial=pack("<I",size+(version<<16))+bytes(size-4)
        buff=self.buffer
        guard=bytes(range(16))
        self.w(buff-16,guard+initial+guard)
        self.count=0
        self.mask=mask
        self.path=path
        self.status=status
        self.data=data
        rc=cdecl(self,self.entry,self.card,mask,buff)&0xffffffff
        check(self.count==1 and rc==(0 if status==-174 else status&0xffffffff),"EDID status")
        final=bytearray(initial)
        if status in (0,-174):
            final[4:4+min(len(data),256)]=data[:256]
        if version>=2:
            n=min(len(data),256) if status in (0,-174) else 256
            final[260:264]=pack("<I",n)
        check(self.r(buff-16,size+32)==guard+bytes(final)+guard,"EDID payload and length")
        return pack("<I",rc)+bytes(final)

def emit(root,core,out):
    images={"November-x86":PE(member(root,"target","nvapi.dll")),
            "AMD64":PE((core/"nvapi64.dll").read_bytes()),"WOW64":PE((core/"nvapi.dll").read_bytes())}
    report={}
    for label,p in images.items():
        runs=[]
        for moved in (False,True):
            c=Client(p,moved,label=="November-x86")
            evidence=[]
            for version,mask,rev,extensions,path in product((1,2,3),(1,4,0x200,0x40000),(3,4),(0,1,2,3,5,31),(0,1)):
                raw=record(rev,extensions)
                for status in (0,-174,-1):
                    evidence.append(c.test(version,mask,raw,status,path))
            runs.append(digest(b"".join(evidence)))
        check(runs[0]==runs[1],"NVAPI EDID relocation")
        report[label]=dict(sha256=p.sha,binding_rva=hex(c.entry),response_sha256=runs[0],cases_per_base=len(evidence))
    check(len({v["response_sha256"] for v in report.values()})==1,"NVAPI EDID clients differ")
    out.write_text(json.dumps(dict(images=report,load_addresses=["preferred","relocated"],
        versions=[1,2,3],via="single output mask",provider="controlled"),indent=2,sort_keys=True)+"\n")
    print("Public EDID result matches in all three NVAPI clients",len(evidence),"cases per base",flush=True)
