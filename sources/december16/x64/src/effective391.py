"""Preserve the native XP x64 quantizer with the release's effective coordinates."""
from struct import pack,unpack
from capstone import Cs,CS_ARCH_X86,CS_MODE_64,CS_GRP_JUMP
from capstone.x86 import X86_REG_RIP,X86_OP_MEM,X86_OP_IMM
import coff
from pebuild import assemble,i32
from images import check

def private(e,name,start,end,changes):
    """Rebind the original routine's direct calls and chain its unwind rows."""
    p=e.p
    b=bytearray(p.raw(start,end-start))
    dest=e.here(code=True)
    md=Cs(CS_ARCH_X86,CS_MODE_64)
    md.detail=True
    count=0
    calls=set()
    for op in md.disasm(bytes(b),start):
        pos=op.address
        i=pos-start
        count+=op.size
        for arg in op.operands:
            check(arg.type!=X86_OP_MEM or arg.mem.base!=X86_REG_RIP,"unexpected RIP data")
        if op.group(CS_GRP_JUMP):
            check(op.operands[0].type==X86_OP_IMM and start<=op.operands[0].imm<end,"external branch")
        if pos in changes:
            old,replace=changes[pos]
            check(op.bytes.hex()==old and len(replace)==op.size,"clock call guard "+hex(pos))
            b[i:i+op.size]=replace
            calls.add(pos)
        elif op.mnemonic=="call" and op.operands[0].type==X86_OP_IMM:
            check(op.bytes[0]==0xe8 and op.size==5,"relative call")
            b[i+1:i+5]=i32(op.operands[0].imm-(dest+i+5))
    check(count==len(b) and calls==set(changes),"incomplete effective routine")
    check(not any(start<=k<end for k in e.reloc),"absolute effective reference")
    check(e.fn(name,bytes(b))==dest,"code placement")
    shift=dest-start
    rows=[r for r in e.oldrf if start<=r[0]<end]
    check(rows[0][0]==start and rows[-1][1]==end,"runtime extent")
    for first,last,ptr in rows:
        flags,_,n,_=p.raw(ptr,4)
        if flags==1:
            e.rf.append((first+shift,last+shift,ptr))
        else:
            check(flags==0x21,"unexpected clock handler")
            length=4+4*((n+1)//2)
            r,s,u=unpack("<III",p.raw(ptr+length,12))
            check((r,s,u)==rows[0],"native chained parent")
            info=p.raw(ptr,length)+pack("<III",r+shift,s+shift,u)
            e.runtime(name+"."+hex(first),first+shift,last-first,info)
    return dest

def install(e,late):
    for r,h in {0x2742d4:"80bad30e000000",0x2742ec:"e80ff9f5ff",0x3d12ae:"f7a4de9c050000",
                0x3d1218:"488d88c0270000",0x3d1259:"807d481f",0x4da333:"8b92d8000000",
                0x35f452:"4869c0a8080000",0x35f459:"488d8408f00a0000",
                0x158730:"8b6bfc",0x1587b3:"ff96e0020000",0x158a1a:"894308",
                0x158a24:"89430c",0x158b12:"488b9c24a8000000",0x3d8571:"c644242800"}.items():
        check(e.p.raw(r,len(h)//2).hex()==h,("effective ABI",hex(r)))
    def emit(k,code,chain=None,**kw):
        b=assemble("effective391.asm",DEST=e.here(code=True),WHICH=code,LATE=late,**kw)
        return e.fn("effective."+k,b,chain=chain)
    e.hook(0x2742e0,"41b82c010000",emit("settle",0,0x2742e0),"391 memory script delay")
    pub=coff.link(e,"public391",["public391.c"],dict(xp_state391=0x35f450,late_ucode=late))
    e.hook(0x158af2,"ffc14883c32c",emit("nominal",1,0x158af2,PUBLIC=pub["nominal391"]),"391 public bounds")
    # Preserve the hardware-specific VF selection, search and rounding.
    # The 391 effective path omits the post-conversion domain adjustment.
    leaf=private(e,"effective.point",0x4da760,0x4da96e,{
        0x4da8a4:("e847caf1ff",b"\x31\xc0\x90\x90\x90"),
        0x4da8d9:("80bd2b2c000000",b"\xe9"+i32(0x4da928-0x4da8de)+b"\x90\x90")})
    point=emit("point_call",4,FIELD=0x158,PARENT=0x4da760,COPY=leaf)
    def rewrite(base,entries,target):
        dest=e.here(code=True)
        return {r:(opcode,b"\xe8"+i32(target-dest-(r-base)-5)+b"\x90") for r,opcode in entries}
    helper=private(e,"effective.domain",0x4da2f0,0x4da3fe,
                   rewrite(0x4da2f0,[(0x4da3cb,"ff9358010000")],point))
    domain=emit("domain_call",4,FIELD=0x110,PARENT=0x4da2f0,COPY=helper)
    query=private(e,"effective.query",0x3d1200,0x3d139d,
                  rewrite(0x3d1200,[(k,"ff9510010000") for k in (0x3d12de,0x3d12ff,0x3d131d)],domain))
    e.hook(0x3d1200,"4053555657",emit("select",2,EFFECTIVE=query),"391 effective limits")
    e.hook(0x3d857b,"41ff9598080000",emit("curve",3,EFFECTIVE=query),"391 curve limits",True)
