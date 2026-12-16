"""XP AMD64 PMU envelope with shared DMEM reservations and ACR messages."""
from images import check
from pebuild import assemble
import coff
POOL=dict(new_pool391=0x37fd8,free_pool391=0x37fd2)
def install(e,late,table):
    guards={0x37fd2:"ff2538854f00ff252a854f00",0x3981e5:"8b4708",0x3981f5:"488b4718",
            0x398204:"8b470c8b4f24",0x39821a:"334710",0x39839a:"334728",
            0x398228:"4c896c2420",0x398238:"4983c128",0x3984d5:"4d8bcf458bc6488bce488bd0",
            0x3984e9:"8be885c0",0x31ebcd:"488bd7",0x31ece8:"488bd7",0x27adbc:"488bd7"}
    for k,b in guards.items():
        check(e.p.raw(k,len(b)//2).hex()==b,"RPC transfer "+hex(k))
    getter=e.fn("rpc.status_table",assemble("rpc391.asm",DEST=e.here(code=True),WHICH=0,TABLE=table))
    ext=dict(POOL,late_ucode=late,status391=getter)
    s=coff.link(e,"rpc391",["rpc391.c"],ext)
    for site in (0x31ebda,0x31ecf8,0x27add4):
        e.hook(site,"ff9740030000",s["acr391"],"ACR RPC transport",True)
    for i,site,b,name in ((1,0x39823c,"ff9388030000","workspace"),(2,0x3984e1,"4c896c2420ff5078","envelope")):
        blob=assemble("rpc391.asm",DEST=e.here(code=True),WHICH=i,RESERVE=s["reserve391"],QUEUE=s["queue391"])
        e.hook(site,b,e.fn("rpc."+name,blob,chain=site),"PMU "+name)
    return ext
