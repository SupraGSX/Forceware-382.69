"""Paired HDMI and SCDC on the XP 368.81 AMD64 control, resource and mode ABIs."""
from images import check
from pebuild import assemble,u32
import coff

def mini(e,audio):
    p=e.p
    # Cross-check I2C protocol, unmodified DFP descriptor, legacy board
    # adjustment, SOR factory/readout and RM SET/GET message sizes.
    for site,prior in [
        (0x542fe0,"f01e0000e638df00"),(0x1ba1b1,"41ff95e8040000"),
        (0x1285d,"0faf8614100000"),(0x191f04,"3b9100180000"),
        (0x129c9d,"48898200020000"),(0x33d1ce,"8993c8030000"),
        (0x441ca4,"4889ab78060000"),(0x4e2790,"899194000000c7819c00000002000000"),
        (0x4e27d0,"8b8198000000"),(0x40db66,"8b8630070000"),
        (0x892340,"8a0273001400000060da410000000000"),
        (0x8923b0,"930273000c00000050a2410000000000")]:
        check(p.raw(site,len(prior)//2)==bytes.fromhex(prior),("HDMI layout",hex(site)))
    state=e.working("scdc.slots",bytes(1288),4096)
    def stub(key,mode,frame=0,chain=None,**params):
        return e.fn("hdmi."+key,assemble("hdmi.asm",DEST=e.here(code=True),WHICH=mode,**params),frame,chain=chain)
    x=coff.link(e,"hdmi",["hdmi/policy.c","hdmi/adapter.c","hdmi/scdc.c"],
                dict(readCaps=audio["readCaps"],nativeHdmi=0x1c000,rmControl=0x15490,legacyQuery=0x433f0,
                     signature560=0x1b7f00,cast560=0xba600,metadata560=stub("metadata",0,DATA=0x542fe0),
                     state_address=stub("slots",1,DATA=state),delay_native=0x4fb10))
    for site in (0x542fe0,0xbb5e3,0xbb5f3,0xbb69c):
        e.edit(site,u32(0x1ef0),u32(0x1f00),"DFP owned adapter extension")
    e.hook(0x1ba0b0,"48895c2418",x["probe560"],"adapter identity and optional Type 2 limit")
    e.hook(0x1b9be1,"4489a670160000",stub("partners",2),"invalidate both adapter records",True)
    budget=stub("budget-edi",3,40,FUNC=x["budget560"])
    for site in (0x341d98,0x341dac):
        e.hook(site,"418bbc24c8030000",budget,"adapter bound before TMDS replication",True)
    e.hook(0x341db6,"418b8424c8030000",stub("budget-eax",4,40,FUNC=x["budget560"]),"adapter bound before RGB depth",True)
    e.hook(0x27e89,"488bcfc744247003000000",stub("early",5,40,FUNC=x["bridge"]),"initial HDMI limits",True)
    e.hook(0x2aaf6,"836720fb8b742444",stub("late",6,40,FUNC=x["bridge"]),"refresh HDMI limits",True)
    e.hook(0x40a349,"f64608017413",stub("command",7,chain=0x40a349,FUNC=x["transaction"]),"paired mode commands")
    e.hook(0x40a3c7,"8b56044c8d442460",stub("resolve",8,40,FUNC=x["applyClock"]),"resolve TMDS rate against source and adapter",True)
    e.hook(0x32e499,"488b84249000000041b1a8498bd5448b809c060000488bcf40886c2428c64424202041ff95c0040000",
           stub("setup",9,chain=0x32e499,FUNC=x["setup554"]),"SCDC retry, confirmation and RR compatibility")
    return x

def display(e):
    p=e.p
    check(p.raw(0x542b8,17)==bytes.fromhex("448b81b80000008b9190000000488b4908"),"AMD64 RM handles")
    check(p.raw(0x503e0,5)==bytes.fromhex("48895c2408") and p.raw(0x503f9,7)==bytes.fromhex("4881ec10060000"),"mode frame")
    check(p.raw(0x4e887,8)==bytes.fromhex("c74424402e780000") and p.raw(0x51c6c,5)==bytes.fromhex("e86fe7ffff"),"mode query and caller")
    def stub(key,mode,alloc=0,chain=None,**params):
        return e.fn("hdmi."+key,assemble("hdmi-mode.asm",DEST=e.here(code=True),WHICH=mode,**params),alloc,chain=chain)
    e.hook(0x46670,"817d1888840200",stub("guard",0,72),"retain HDMI output over DVI threshold",True)
    ctrl=stub("scdc-io",1,72)
    e.hook(0x50418,"44897c2470",stub("latch",2),"initialize mode latch",True)
    e.hook(0x50f88,"f6832c010000f0",stub("begin",3,chain=0x50f88,CONTROL=ctrl),"arm high-rate HDMI transaction")
    e.edit(0x5160b,bytes.fromhex("b301eb0232db"),bytes.fromhex("b001eb0232c0"),"preserve PDEV for transaction end")
    e.hook(0x51611,"4d85e47409498bcc",stub("end",4,chain=0x51611,CONTROL=ctrl),"finish mode transaction before cleanup")
    e.hook(0x5169b,"4088ac24e8010000",stub("result-init",5),"initialize mode set result",True)
    e.hook(0x51c71,"41ffc44883c504",stub("result-next",6),"retain any mode set failure",True)
    e.hook(0x51fad,"488bb424c0010000",stub("result",7),"propagate mode set result",True)
