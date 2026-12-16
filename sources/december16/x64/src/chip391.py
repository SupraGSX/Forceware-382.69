"""GP107 clock and GP108 copy-engine corrections from the XP release."""
import coff
from pebuild import assemble
from images import check

def install(e,late):
    for r,b in {0x307926:"488bd9",0x30793c:"ff9380030000",0x307974:"ff9380030000",
                0x2f5115:"4c89442418488954241048894c2408",0x2f512d:"4881ecf8000000",
                0x2f526c:"8b5f34",0x2f5301:"448d430c",0x2f530e:"ff96e0010000",
                0x2f5314:"448d430e",0x2f5321:"ff96e0010000",0x2f5ae2:"418bcc",
                0x2f5b11:"438d841800100000",0x2f5b24:"49f7f0",0x2f5c6e:"448b942480000000"}.items():
        check(e.p.raw(r,len(b)//2).hex()==b,("chip ABI",hex(r)))
    s=coff.link(e,"chip391",["chip391.c"],{})
    for k,(addr,old,name) in enumerate(((0x307929,"41b934401000","GP108 CE map"),
                                        (0x2f5b0c,"44895c2440","GP107 SDM"))):
        b=assemble("chip391.asm",DEST=e.here(code=True),WHICH=k,LATE=late,SDM=s["sdm391"])
        e.hook(addr,old,e.fn("chip."+str(k),b,chain=addr),name)
