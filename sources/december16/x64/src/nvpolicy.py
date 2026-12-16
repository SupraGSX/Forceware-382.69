"""Native and WOW64 NVAPI policy status, GP107 topology and architecture checks."""
from pathlib import Path
from images import check,digest,member,PE
from pebuild import u32,assemble,i32
import coff

def install(e,root):
    p=e.p
    wide=p.ptr==8
    def stub(key,mode,frame=0,chain=None,**args):
        return e.fn("nvapi."+key,assemble("nvpolicy.asm",DEST=e.here(code=True),WHICH=mode,WIDE=int(wide),**args),frame,chain=chain)

    # QueryInterface rows contain a function pointer followed by the ID.
    if wide:
        for site,key,target in [(0x369bd0,0x2ddfb66e,0x10c9a0),(0x369eb0,0xd8265d24,0x115300),
                                (0x36b230,0x00d57b3b,0x140090),(0x36b300,0x8d877b8f,0x140ac0)]:
            check(p.num(site+8)==key and p.num(site,"<Q")==p.base+target,"NVAPI dependency")
        check(digest(Path(__file__).with_name("c").joinpath("nvapi-voltage.c").read_bytes())==
            "cf7c29cefbbf84b6100a56f39d47456aec76f316b6bab1906809d82725659c7b","voltage policy source")
        x=coff.link(e,"voltage",["nvapi-voltage.c"],{})
        rows=[(0x36b560,0x146aa0),(0x36a5d0,0xd2090)]
        targets=[stub(key,0,72,OLD=old,POLICY=x["gp419_"+key]) for key,(pos,old) in zip(("current","legacy"),rows)]
        check(p.raw(0x115e7f,12)==bytes.fromhex("8944246885c00f8534070000"),"topology RM result")
        e.hook(0x115e7f,"8944246885c0",stub("topology",1),"GP107 hidden topology readings",True)
        for key,reg,site in (("info","rdi",0x14269b),("status","rbx",0x142c0a),
                             ("read","r12",0x1474bf),("write","r12",0x1478ae)):
            check(p.raw(site+5,2)==b"\x84\xc0","OS predicate")
            e.hook(site,b"\xe8"+i32(0x1baa20-site-5),stub("class-"+key,2,56,HANDLE=reg),"GP107/108 voltage API classification",True)
    else:
        # The WOW64 DLL has different internal addresses from the XP x86
        # product. Rebind the two private position-independent entry points.
        ref=PE(member(root,"target","nvapi.dll"))
        b=bytearray(ref.raw(0x351000,0x400))
        check(ref.sha=="39e8457527090affc1ac9f169718718d0d354b29c7ee484f4554113bb35d1d3e" and
              digest(b)=="e8488f8fda05e6243b057617c5da0252ba0b65179e643f4e030d4402a1878f54","x86 reference")
        rows=[(0x2dc408,0x12f6a0),(0x2dbc40,0xc15c0)]
        start=e.here(code=True)
        for entry,(site,local),prior in zip((0,0x49),rows,(0x12f6f0,0xc1600)):
            for pos,old,new in [(12,0x351009+entry,start+9+entry),(30,0xfa690,0xfa660),
                                (37,0x129bb0,0x129b70),(44,0x1291c0,0x129180),(51,prior,local)]:
                j=entry+pos
                check(b[j:j+4]==u32(ref.base+old),"WOW64 function target")
                b[j:j+4]=u32(p.base+new)
        v=e.fn("nvapi.voltage32",bytes(b))
        targets=[v,v+0x49]
        e.hook(0x102e41,"8b5dcc807b0400",stub("topology",1),"GP107 hidden topology readings")
        arch=stub("class",2)
        for site in (0x12b67b,0x12bb8b,0x1300d5,0x1304d5):
            check(p.raw(site+5,2)==b"\x84\xc0","WOW64 OS predicate")
            e.hook(site,b"\xe8"+i32(0x195e70-site-5),arch,"GP107/108 voltage API classification",True)
    for (site,old),target,key in zip(rows,targets,(0x465f9bcf,0xc16c7e2c)):
        check(p.num(site+p.ptr)==key,"NVAPI dispatch key")
        e.ref(site,old,target,"NVAPI board policy reporting")
