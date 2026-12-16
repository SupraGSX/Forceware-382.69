"""Native-width EDID cache, audio and CTA summary paths."""
from pathlib import Path
from images import check,digest
from pebuild import assemble
import coff

def mini(e):
    p=e.p
    b=Path(__file__).resolve().parent/"c/audio"
    check(digest((b/"edid-blocks.c").read_bytes())=="88a07865a90536e9bdf40f2e8fff01a603926ef16611ee4b9fa6ba71ce41f49c","CTA parser")
    check(p.raw(0x11b08,12).hex()=="8b93640c00008b8b380c0000" and p.raw(0x11b3a,5).hex()=="4c897c2438","XP AMD64 EDID request")
    check(p.raw(0x1138e,5).hex()=="6689442420","audio transport")
    check(p.raw(0x50ec86,7).hex()=="4c8bd04c8d4704" and p.raw(0x50ee14,6).hex()=="498bc0482bc7","CTA bounds")
    x=coff.link(e,"audio",["audio/edid-blocks.c","audio/audio-mini.c"],
        dict(rmControl=0x15490,allocatePool=0x37fd8,freePool=0x37fd2,findDisplay=0x10c60,
             nativeSummary=0x50ebe0,nativeRate=0x10e20,nativeMulDiv=0x50e320))
    def stub(name,which,frame=0,chain=None):
        return e.fn("audio."+name,assemble("audio.asm",DEST=e.here(code=True),WHICH=which,GATE=x["audioGate"],
            PARSED=x["parsedAudio"],SUMMARY=x["refreshSummary"],SINK=x["sinkAudio"]),frame,chain=chain)
    for site,h in {0x19e40b:"3d00010000",0x19e438:"4489642428",0x19e43d:"448ba424f8000000",
                   0x19e45a:"85c00f85e60c0000",0x19e462:"8b442440",0x19e492:"807f7e01",
                   0x19e4b0:"85f6",0x19e4c1:"4c8d8c24f0000000"}.items():
        check(p.raw(site,len(h)//2).hex()==h,"legacy EDID copy")
    length=assemble("edid_length.asm",DEST=e.here(code=True))
    e.hook(0x19e455,"e896a3e9ff",e.fn("audio.legacy_length",length,chain=0x19e455),
           "legacy EDID copied length for multiple extensions")
    e.hook(0x1c070,"48895c2408",stub("gate",0),"complete cached discovery audio")
    e.hook(0x11393,"e888fbffff",x["audioSource"],"per-descriptor audio source and timing budget",True)
    e.hook(0x1d021,"e8ba1b4f00",stub("parsed",1),"bounded full EDID audio projection",True)
    e.hook(0x27d53,"e8886e4e00",stub("summary",2),"refresh primary summary before blacklist",True)
    e.hook(0x1ce5f,"41f6873d2c000040",stub("dp",3,40),"DP sink audio discovery",True)
    e.hook(0x50ed7b,"410fb608440fb6c8",stub("vendor",4,chain=0x50ed7b),"bounded legacy vendor priority")
    return x

def display(e,io):
    p=e.p
    check(p.raw(0x53e00,14).hex()=="4c894424188954241048894c2408" and
          p.raw(0x546a6,6).hex()=="ff15e46d8000","ELD frame and IO")
    x=coff.link(e,"eld",["audio/audio-disp.c"],dict(mode_io=io))
    def stub(key,failure):
        return e.fn("eld."+key,assemble("eld.asm",DEST=e.here(code=True),FUNC=x[key],FAILURE=failure),40)
    e.hook(0x54681,"498b4f08488d442440",stub("validateEld",0),"check native ELD before submission",True)
    e.hook(0x546b0,"488b7c2448",stub("failedEld",1),"one ELD clear before cleanup",True)
    # Allocation failures retain their own path. In particular, the native
    # 782e failure exits before freeing any of the six completed allocations.
    for site,prior in [(0x5407c,"b801000000"),(0x540bf,"488b7c2448"),
                       (0x544b2,"bd01000000"),(0x544fe,"488b7c2448"),(0x54594,"488b7c2448")]:
        e.hook(site,prior,0x546b0,"route post-allocation ELD failure through cleanup")
