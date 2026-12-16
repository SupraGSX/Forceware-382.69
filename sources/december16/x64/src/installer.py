"""Assemble the XP AMD64 NVIDIA installer using the complete native package inventory."""
from pathlib import Path
import re,datetime,shutil,json,os,sys
from xml.etree import ElementTree as ET
from images import check,digest,INPUTS,member
from models import display,sections
from build import recipe
from package import MAIN,make_inf
from sfx import inventory,sha,repack,extract

def set_inventory(data,folder):
    # Unlike the 32-bit build the native package also ships the WOW64 stack.
    # Regenerate the manifest from its exact case-preserving filesystem names.
    names=sorted(p.name for p in folder.iterdir() if p.is_file())
    check(len(names)==len({x.lower() for x in names}),"case aliases")
    entries=b"".join(b'<file name="'+k.encode("ascii")+b'"/>' for k in names)
    data,n=re.subn(rb'(?<=<manifest>).*?(?=</manifest>)',b"\r\n\t\t"+entries,data,flags=re.S)
    check(n==1,"manifest count")
    return data

def verify_manifest(folder,path):
    doc=ET.parse(folder/path)
    names=[k.attrib['name'] for k in doc.findall(".//manifest/file")]
    actual=[p.name for p in folder.iterdir() if p.is_file()]
    check(len(names)==len(actual) and sorted(s.casefold() for s in names)==sorted(s.casefold() for s in actual),
          ("NVI file listing",path,len(names),len(actual)))
    return len(actual)

def version(data,day):
    out,count=re.subn(rb'timestamp="2016-[^"]+"',f'timestamp="{day.isoformat()}T12:00:00"'.encode(),data)
    check(count==1 and out.count(b"368.81")==1,"manifest version")
    return out.replace(b"368.81",b"382.69")

def update_inf(path,day):
    t=path.read_bytes()
    if path.name!=MAIN:
        t,n=re.subn(rb'(?im)^CatalogFile[ \t]*=[ \t]*NV4_DISP.CAT[ \t]*',b"; Unsigned experimental build",t)
        check(n==1,"catalog reference "+path.name)
        t,n=re.subn(rb'(?im)^DriverVer[ \t]*=[ \t]*07/10/2016,[ \t]*10\.18\.13\.6881',f"DriverVer   = {day:%m/%d/%Y}, 10.18.13.8269".encode(),t)
        check(n==1,"driver date "+path.name)
    check(t.count(b"6436881.dll")==4,"coinstaller names")
    t=t.replace(b"6436881.dll",b"6438269.dll")
    key=b"nv4_mini.sys,nv4_mini.sys,nv4mtmp.sys"
    check(t.count(key)==1,"copy directive")
    t=t.replace(key,key+b",0x00004000")
    check(b"36881" not in t and b"nv4_disp.cat" not in t.lower(),"old package references")
    path.write_bytes(t)

def panel(root,components,work,dest,day,rev):
    native=root/"x64-cpl"
    cpl=work/"control"
    expected=recipe("delivery")
    check(inventory(native)==expected["stock"]["x64-cpl"],"Control Panel stock")
    shutil.copytree(native,cpl,copy_function=shutil.copyfile)
    count=0
    recorded=json.loads((components/"components.json").read_text())
    for name,s in expected["modules"].items():
        if s["group"]!="Control Panel":continue
        check(sha(components/name)==recorded[name]["sha256"] and s["sha"]==sha(cpl/name),"page server "+name)
        shutil.copyfile(components/name,cpl/name)
        count+=1
    check(count==51,"Control Panel coverage")
    nvi=cpl/"DisplayControlPanel.nvi"
    nvi.write_bytes(version(nvi.read_bytes(),day))
    cfg=cpl/"setup.cfg"
    check(cfg.read_bytes().count(b"368.81")==1,"Control Panel config")
    cfg.write_bytes(cfg.read_bytes().replace(b"368.81",b"382.69"))
    check(verify_manifest(cpl,nvi.name)==472,"nested files")
    check(ET.parse(cfg).getroot().get("version")=="382.69","panel revision")
    return repack(root/"x64/Display.Driver/NvCplSetupInt.exe",cpl,dest,work,day,rev,False)

def other(root,package,title):
    target=root/"target"
    # Both stock setup.cfg files start out identical. Keep all localization
    # and the 11-9 PhysX dependency choice, with x64-specific product labels.
    cfg=package/"setup.cfg"
    original=(target/"setup.cfg").read_bytes()
    check(original.count(b"Forceware 382.69 (11-9-2026)")==29,"localized package names")
    # The network-dependent optional packages pull in a global .NET/WIC
    # prerequisite, even on a clean system installing only Display.Driver.
    # Keep these payloads intact but limit Setup's search to the offline suite.
    local={"NVI2","Display.Driver","Display.NView","HDAudio","PhysX","MSVCRT"}
    optional={"Display.Optimus","Display.Update","GFExperience","GfExperienceService","LEDVisualizer",
              "MS.NET","Network.Service","NvVAD","ShadowPlay","ShieldWirelessController","Update.Core"}
    check({p.name for p in package.iterdir() if p.is_dir()}==local|optional,"setup root directories")
    key=br'<deselect name="english\**\*"/>'
    check(original.count(key)==1,"installer package search")
    filters=[br'<deselect name="'+name.encode()+br'\**\*"/>' for name in sorted(optional)]
    updated=original.replace(key,b"\r\n\t\t\t".join([key]+filters))
    cfg.write_bytes(updated.replace(b"Forceware 382.69 (11-9-2026)",title.encode()))
    xml=ET.parse(cfg)
    check(xml.getroot().get("version")=="382.69" and not any(q.get("name")=="Display.Driver!Feature.Physx" for q in xml.iter("property")),"PhysX policy")
    skips={x.get("name") for x in xml.findall("./install/search/deselect")}
    check(skips=={s+"\\**\\*" for s in optional|{"english"}},"offline discovery filter")
    proxies={node.get("name").split("/")[-1].lower() for node in xml.iter("file") if node.get("core")=="true"}
    check({"nvprxy32.dll","nvprxy64.dll","nvi2.dll","nvi2systemservice64.sys"}<=proxies,"native setup support")
    gfe=package/"GFExperience/GFExperience.nvi"
    # XP Professional x64 reports 5.2 on AMD64. Preserve the native SP2 check.
    original=(target/"GFExperience/GFExperience.nvi").read_bytes()
    old=b'<filter name="XP64" min="5.1" max="5" platform="amd64"/>'
    check(original.count(old)==1,"XP64 GFE guard")
    gfe.write_bytes(original.replace(old,b'<filter name="XP64" min="5.2" max="5.2" platform="amd64"/>'))
    doc=ET.parse(gfe)
    check(any(x.get("minServicePack")=="2" for x in doc.findall(".//if[@filter='XP64']/os")),"SP2 rule")
    # The stock HDA packages share the same INF bytes on x86 and AMD64.
    # Retain every added hardware ID without asserting a stock signature for
    # the edited INF. Keep the original driver and component versions.
    folder=package/"HDAudio"
    hda=folder/"nvhda.inf"
    check(sha(hda)=="c2e05bd91d61dd52e13037525eabeb4aaabbaef9ccf6018a0023278ba90f18cd","HDA input")
    h=(target/"HDAudio/nvhda.inf").read_bytes()
    check(h.count(b"CatalogFile=nvhda.cat")==1 and h.count(b"HDAUDIO\\FUNC_01")-hda.read_bytes().count(b"HDAUDIO\\FUNC_01")==52,"HDA routes")
    hda.write_bytes(h.replace(b"CatalogFile=nvhda.cat",b"; Unsigned experimental INF"))
    nvi=folder/"HDAudio.nvi"
    nvi.write_bytes(nvi.read_bytes().replace(b'<file name="nvhda.cat" />',b''))
    check(verify_manifest(folder,nvi.name)==13,"HDA manifest")
    (package/"ListDevices.txt").write_bytes((target/"ListDevices.txt").read_bytes().replace(b"45 display INF",b"43 display INF").replace(b"Forceware 382.69:",title.encode()+b":"))


def assemble(root,built,components,out,rev,day):
    check(re.fullmatch("[A-Z][0-9]{2,3}",rev),"revision name")
    out.mkdir(parents=True,exist_ok=False)
    spec=recipe("delivery")
    stock=spec["stock"]["x64"]
    check(inventory(root/"x64")==stock,"stock XP x64 outer inventory")
    for rel,h in spec["reference"].items():
        check(sha(root/"target"/rel)==h,"Nov 9 reference "+rel)
    changed=json.loads((built/"changes.json").read_text())
    check(changed["scope"]=="desktop" and len(changed["files"])==10,"driver stage")
    check(changed["date"]==day.isoformat(),"module dates")
    all_modules={n:built/n for n in changed["files"]}
    for n,s in changed["files"].items():check(sha(all_modules[n])==s["sha256"],"driver module "+n)
    additional=json.loads((components/"components.json").read_text())
    check(set(additional)==set(spec["modules"]),"additional modules")
    for name,s in spec["modules"].items():
        if s["group"]!="Outer":continue
        path=components/name
        check(sha(path)==additional[name]["sha256"] and s["sha"]==additional[name]["stock"],"additional file "+name)
        all_modules[name]=path
    check(len(all_modules)==18,"outer module count")
    mapping={}
    for name in all_modules:
        rel="Display.Driver/"+name
        src=rel if rel in stock else rel[:-1]+"_"
        check(src in stock and src not in mapping,"outer source "+name)
        mapping[src]=rel
    extra={"Display.Driver/nv4_disp.cat","Display.Driver/NvCplSetupInt.exe","HDAudio/nvhda.cat"}
    main=out/"package"
    title=f"Forceware 382.69 XP x64 {rev} ({day:%m-%d-%Y})"
    wire={**mapping,"Display.Driver/nv4_dispi.inf":"Display.Driver/nv4_dispi.inf"}
    for src in stock:
        dest=main/src
        dest.parent.mkdir(exist_ok=True,parents=True)
        if src not in extra|set(wire):shutil.copyfile(root/"x64"/src,dest)
    for src in (root/"x64").rglob("*"):
        if src.is_dir():(main/src.relative_to(root/"x64")).mkdir(parents=True,exist_ok=True)
    dd=main/"Display.Driver"
    for name,path in all_modules.items():
        check(not (dd/name).exists(),"unexpected component")
        shutil.copyfile(path,dd/name)
    before,stats=display(root,"x64")
    ids=make_inf(root,dd/MAIN,"desktop",day,rev)
    for path in sorted(dd.glob("*.inf")):update_inf(path,day)
    actual,stats=display(out,"package")
    check(stats==dict(display_infs=43,hardware_ids=2004,device_ids=282,main_inf_models=207),("device coverage",stats))
    check(actual==dict(before,**ids),"OEM or subsystem mismatch")
    control=panel(root,components,out,dd/"NvCplSetupInt.exe",day,rev)
    nvi=dd/"DisplayDriver.nvi"
    d=version(nvi.read_bytes(),day)
    d,n=re.subn(b'<string name="title" value="[^"]*"/>',b'<string name="title" value="Forceware Graphics Driver"/>',d)
    check(n==29,("component titles",n))
    nvi.write_bytes(set_inventory(d,dd))
    check(verify_manifest(dd,nvi.name)==74,"outer display files")
    other(root,main,title)
    layout=inventory(main)
    check(set(layout)==(set(stock)-set(mapping)-{"Display.Driver/nv4_disp.cat","HDAudio/nvhda.cat"})|set(mapping.values()),
        "outer file inventory")
    for src in stock:
        if src in extra or src in wire or src in {"setup.cfg","ListDevices.txt","GFExperience/GFExperience.nvi","HDAudio/nvhda.inf","HDAudio/HDAudio.nvi","Display.Driver/DisplayDriver.nvi"}:continue
        if src.startswith("Display.Driver/") and src.endswith(".inf"):continue
        check(sha(main/src)==stock[src],"stock component changed "+src)
    notes=f"""{title}

Experimental, unsigned XP Professional x64 SP2 development package.
Start with a disposable offline XP test image and a powered-off backup.
Test hardware is the GeForce GTX 1080 Ti, PCI 10DE:1B06.
The presence of a model in a list does not establish support for that card.
GP107 and GP108 power and firmware support remain under development.
The offline Setup profile omits GeForce Experience and its Internet and
.NET dependencies. All NVIDIA component files remain in the package.
Use Custom installation to choose the display driver. Restart before testing.
Keep system signing settings unchanged. Restore the backup after any
persistent device error, missing display or instability.

Native binaries and WOW64 components are based on NVIDIA 368.81.
The behavioral reference is the November 9, 2026 Forceware 382.69 project.
https://github.com/SupraGSX/Forceware-382.69/releases/tag/382.69-2026-11-09
NVIDIA components remain subject to their original terms. See EULA.txt.
Adaptation source and licensing are supplied separately.
"""
    (main/"README-X64.txt").write_bytes(notes.replace("\n","\r\n").encode("ascii"))
    listing=inventory(main)
    checks="".join(f"{v}  {k}\r\n" for k,v in sorted(listing.items()))
    (main/"SHA256SUMS.txt").write_bytes(checks.encode("utf8"))
    record=dict(variant=rev,title=title,date=day.isoformat(),base=INPUTS["x64"],reference=INPUTS["target"],
      models=stats,display_members=74,display_modules={k:sha(p) for k,p in all_modules.items()},package=inventory(main),
      control=control,display_inf=sha(dd/MAIN),unchanged_stock=sum(v==layout.get(k) for k,v in stock.items()))
    check(len(record["package"])==631,"package size")
    (out/"layout.json").write_text(json.dumps(record,indent=2,sort_keys=True)+"\n")
    return record

def wrap(exe,out):
    record=json.loads((out/"layout.json").read_text())
    check(sha(exe)==INPUTS["x64"],"outer envelope hash")
    day=datetime.date.fromisoformat(record["date"])
    rev=record["variant"]
    file=out/f"Forceware-382.69-XP-x64-{rev}-{day.isoformat()}.exe"
    check(inventory(out/"package")==record["package"],"package inputs changed")
    outer=repack(exe,out/"package",file,out,day,rev,True)
    check(outer==record["package"],"installer round trip")
    inner=extract(out/"outer-check/Display.Driver/NvCplSetupInt.exe",out/"nested-check")
    check(inner==record["control"],"embedded installer round trip")
    checked=dict(package_files=len(outer),panel_files=len(inner),sha256=sha(file),file=file.name,bytes=file.stat().st_size,
                 layout=sha(out/"layout.json"),models=record["models"],reextracted=True)
    (out/"installer.json").write_text(json.dumps(checked,indent=2)+"\n")
    return checked

if __name__=="__main__":
    os.umask(0o077)
    if sys.argv[1]=="assemble":
        root,built,extras,out=map(Path,sys.argv[2:6])
        record=assemble(root,built,extras,out,sys.argv[6],datetime.date.fromisoformat(sys.argv[7]))
        print(record["title"],record["models"],len(record["package"]),len(record["control"]))
    elif sys.argv[1]=="wrap":
        print(wrap(Path(sys.argv[2]),Path(sys.argv[3])))
    else:raise ValueError("assemble or wrap")
