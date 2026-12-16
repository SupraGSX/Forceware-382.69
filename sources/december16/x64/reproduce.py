"""Rebuild a pinned, unsigned XP Professional x64 driver and setup.
Operate in new output directories. No system or guest installation occurs.
"""
import argparse,subprocess,datetime,json,os,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT/"src"),str(ROOT/"tests"),str(ROOT)]
from images import check,INPUTS,PE,member
from sfx import sha,extract
import build,verify,components,panel_verify,installer

def read(name):
    return json.loads((ROOT/"evidence"/(name+".json")).read_text())

def run(xp64,ref,dest,stockmini=None,stock=None):
    inputs={"x64":xp64.resolve(),"target":ref.resolve()}
    for key,path in inputs.items():
        check(sha(path)==INPUTS[key],"input mismatch "+key)
    if stock is not None:
        check(stockmini is None,"choose only one original x86 source")
        check(sha(stock)==INPUTS["x86"],"stock XP x86 installer")
        inputs["x86"]=stock.resolve()
    dest.mkdir(parents=True,exist_ok=False)
    layout=read("layout")
    old=read("installer")
    check(old["layout"]==sha(ROOT/"evidence/layout.json"),"published inventory")
    day=datetime.date.fromisoformat(layout["date"])
    variant=layout["variant"]
    with tempfile.TemporaryDirectory(prefix="xp64-") as tmp:
        root=Path(tmp)
        for key,path in inputs.items():
            folder=root/key
            extract(path,folder)
            extract(folder/"Display.Driver/NvCplSetupInt.exe",root/(key+"-cpl"))
        reference=read("x86-control")["installed"]
        check(len(reference)==6,"archived x86 control")
        for filename,row in reference.items():
            p=PE(member(root,"target",row["release_member"]))
            check(p.ptr==4 and p.sha==row["sha256"],"reference binary "+filename)
            if "loaded_page_rounded_size" in row:
                check(row["loaded_page_rounded_size"]==(p.size+4095)&~4095,"x86 loaded size")
        print("Verified and extracted the reference packages and matched the six x86 control files",flush=True)
        core,extras=dest/"driver",dest/"components"
        built=build.build(root,core,day,"desktop")
        test=verify.verify(root,core,["mini","display","ogl","api"])
        check(test["files"]=={n:m["sha256"] for n,m in built["files"].items()}==read("driver-test")["core_files"],"core mismatch")
        (dest/"driver-check.json").write_text(json.dumps(test,indent=2,sort_keys=True)+"\n")
        print("Verified the ten core files at both image bases",flush=True)
        if stockmini is not None:
            import shutil
            stock=root/"x86"/"Display.Driver"
            stock.mkdir(parents=True)
            shutil.copyfile(stockmini,stock/"nv4_mini.sys")
        if stockmini is not None or stock is not None:
            import miniport_sites,constructor_origins
            ledger=dest/"miniport-sites.csv"
            miniport_sites.emit(root,core,ledger)
            constructor_origins.emit(root,core,dest/"constructors.csv")
            check(sha(dest/"constructors.csv")==sha(ROOT/"evidence/constructors.csv"),"constructor map changed")
            check(sha(ledger)==sha(ROOT/"evidence/miniport-sites.csv"),"miniport map changed")
        comp=components.build(root,extras,day)
        ui=panel_verify.verify(root,extras)
        check({n:m["sha256"] for n,m in comp.items()}==read("driver-test")["components"],"component mismatch")
        check(ui==read("driver-test")["panel"],"UI validation mismatch")
        (dest/"component-check.json").write_text(json.dumps(ui,indent=2,sort_keys=True)+"\n")
        print("Verified 59 additional components",flush=True)
        import interfaces,topology_dispatch,amd64_frames,edid_nvapi,native_frames
        interfaces.emit(root,core,extras,dest/"interfaces.json")
        topology_dispatch.emit(root,extras,dest/"topology-dispatch.json")
        amd64_frames.emit(root,core,extras,dest/"amd64-frames.json")
        frames=native_frames.emit(core,extras,dest/"amd64-frames.json")
        (dest/"native-frames.json").write_text(json.dumps(frames,indent=2,sort_keys=True)+"\n")
        edid_nvapi.emit(root,core,dest/"edid-nvapi.json")
        for test_file in ("interfaces.json","topology-dispatch.json","amd64-frames.json","native-frames.json","edid-nvapi.json"):
            check(sha(dest/test_file)==sha(ROOT/"evidence"/test_file),"linkage or page decision changed")
        if stock is not None:
            import user_sites,timing_parity,edid_lineage
            edid_lineage.emit(root,core,dest/"edid-counts.csv")
            check(sha(dest/"edid-counts.csv")==sha(ROOT/"evidence/edid-counts.csv"),"EDID counts changed")
            timing_parity.emit(root,core,dest/"timing-parity.json")
            check(sha(dest/"timing-parity.json")==sha(ROOT/"evidence/timing-parity.json"),"timing results changed")
            user_sites.emit(root,core,extras,dest/"user-sites.csv")
            for f in ("user-sites.csv","user-additions.json"):
                check(sha(dest/f)==sha(ROOT/"evidence"/f),"source inventory changed "+f)
        out=dest/"checkpoint"
        result=installer.assemble(root,core,extras,out,variant,day)
        check(result==layout,"installer layout or payload mismatch")
        if stock is not None:
            import model_inventory
            model_inventory.emit(root,out,dest/"hardware-ids.csv")
            check(sha(dest/"hardware-ids.csv")==sha(ROOT/"evidence/hardware-ids.csv"),"hardware inventory changed")
        current=installer.wrap(inputs["x64"],out)
        print(current["sha256"],current["file"],flush=True)
        check(current==old,"output differs from the recorded SFX. Check the compiler, assembler and compression versions.")
        print("Installer, expanded outer tree and embedded Control Panel are byte-identical.")
        from lab.from_installer import prepare
        disk=out/"Have-Disk.zip"
        prepare(out,root,extras,dest/"driver-check.json",out/"Have-Disk",disk,dest/"driver-test.json")
        check(sha(disk)==(ROOT/"evidence/Have-Disk.sha256").read_text().strip(),"Have Disk archive mismatch")
        check(json.loads((out/"Have-Disk/package.json").read_bytes())==read("package"),"Have Disk manifest")
        from lab.audio_package import build as audio_export
        audio=dest/"HD-Audio.zip"
        audio_export(out,audio)
        check(sha(audio)==(ROOT/"evidence/HD-Audio.sha256").read_text().strip(),"audio ZIP mismatch")
        print("Verified the display and audio ZIPs against the test archives.")
    verify_release(out,dest/"distribution")

def verify_release(out,distribution):
    old=read("installer")
    from release_name import package as release_package
    import setup_selector
    published=release_package(out/old["file"],distribution)
    check(published==read("release-name"),"release name or digest changed")
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["7z","x","-y","-o"+tmp,str(distribution/published["file"]),
                        "Forceware.exe","Display.Driver/nv4_disp.dll","Display.Driver/nv4_mini.sys"],check=True,stdout=subprocess.DEVNULL)
        selector=setup_selector.test(Path(tmp)/"Forceware.exe")
        check(selector==read("setup-selector"),"Windows edition selection")
        print("Verified installer profile selection against simulated OS responses.")
        import rotation_verify
        report=rotation_verify.verify(out/"outer-check/Display.Driver/nv4_disp.dll",
                    Path(tmp)/"Display.Driver",distribution/"Have-Disk.zip")
        check(report==read("rotation-tests"),"rotation behavior changed")
        print("Final display packages agree. AMD64 rotation tests passed.")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xp64",type=Path)
    parser.add_argument("reference",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("--stock-x86-mini",type=Path,help="Optional original x86 368.81 nv4_mini.sys for the source-site audit")
    parser.add_argument("--stock-x86",type=Path,help="Optional original x86 368.81 installer for miniport, constructor and user-mode audits")
    o=parser.parse_args()
    os.umask(0o077)
    run(o.xp64,o.reference,o.out,o.stock_x86_mini,o.stock_x86)
