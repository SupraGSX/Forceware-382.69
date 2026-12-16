"""Repackage the verified XP64 checkpoint under its final product name."""
import datetime,shutil
import json
import os
from pathlib import Path
from struct import pack_into
import subprocess
import sys
import tempfile
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))
from images import check
from build_selector import build
from rotation64 import patch
from package import pack_folder
from pebuild import checksum, timestamp
from sfx import check_seal, extract, sha

TITLE = "Forceware 382.69 x64 (12-14-2026)"
OLD_TITLE = "Forceware 382.69 XP x64 E32 (12-14-2026)"
REPLACEMENTS = {"setup.cfg": 29, "ListDevices.txt": 1,
                "Display.Driver/nv4_dispi.inf": 2, "README-X64.txt": 1}

EXTRAS = {"Forceware.exe","XPSetup.exe","XPSetup.cfg"}
def profiles(root):
    # NVIDIA derives <basename>.CFG from its executable. Keep setup.exe
    # and its conservative config intact, even for a manual re-run.
    build(root/"Forceware.exe")
    (root/"XPSetup.exe").write_bytes((root/"setup.exe").read_bytes())
    cfg = (root/"setup.cfg").read_bytes()
    dirs = ("Display.Optimus","Display.Update","GFExperience","GfExperienceService",
            "LEDVisualizer","MS.NET","Network.Service","NvVAD","ShadowPlay",
            "ShieldWirelessController","Update.Core")
    for d in dirs:
        line = f'\t\t\t<deselect name="{d}\\**\\*"/>\r\n'.encode()
        check(cfg.count(line)==1 and (root/d).is_dir(),d)
        cfg=cfg.replace(line,b"")
    (root/"XPSetup.cfg").write_bytes(cfg)
    doc=root/"README-X64.txt"
    head,found,tail=doc.read_bytes().partition(b"The offline Setup profile")
    check(found,"installer note")
    note="""Start Forceware.exe for automatic Windows edition selection.
On XP Professional x64 SP2 use NVIDIA Custom Setup to review GeForce
Experience 2.11.4.0. If .NET 4 Full is missing, Windows Imaging Component
is needed before the web installer can run. Its download may be unavailable.
Server 2003 x64 and clean XP without those prerequisites use the offline
driver profile. Run setup.exe directly for that profile on either OS.
XPSetup.exe is the internal XP-only entry point. Server is untested.
Includes the Pascal rotation fix for issue 34. XP x64 rotation has
offline test coverage only. Keep a recovery option before switching modes.
"""
    doc.write_bytes(head+note.replace("\n","\r\n").encode()+b"Use Custom installation"+tail.split(b"Use Custom installation",1)[1])
    check(sha(root/"XPSetup.exe")==sha(root/"setup.exe"),"NVIDIA Setup")
    check(ElementTree.parse(root/"GFExperience/GFExperience.nvi").getroot().get("version")=="2.11.4.0","GFE")
    for name,skips in (("setup.cfg",set(dirs)),("XPSetup.cfg",set())):
        config=ElementTree.parse(root/name)
        search=config.find("install/search")
        check({x.get("name") for x in search.findall("deselect")} ==
              {d+"\\**\\*" for d in skips|{"english"}},name+" routing")
        check([x.get("value") for x in config.iter("string") if x.get("name")=="ProductTitle"]==[TITLE]*29,name+" labels")
    return {k:sha(root/k) for k in EXTRAS|{doc.name}}

def package(source, destination):
    reference = json.loads((ROOT / "evidence/installer.json").read_bytes())
    layout = json.loads((ROOT / "evidence/layout.json").read_bytes())
    check(sha(source) == reference["sha256"] and layout["title"] == OLD_TITLE, "checkpoint")
    destination.mkdir(exist_ok=True, parents=True)
    out = destination / (TITLE + ".exe")
    check(not out.exists(), "new target required")
    epoch = timestamp(datetime.date.fromisoformat(layout["date"]))
    with tempfile.TemporaryDirectory(prefix="fw-name-") as tmp:
        temp = Path(tmp)
        root = temp / "package"
        original = extract(source, root)
        check(original == layout["package"], "checkpoint files")
        expected = original.copy()
        for name, count in REPLACEMENTS.items():
            path = root / name
            data = path.read_bytes()
            check(data.count(OLD_TITLE.encode()) == count, name)
            path.write_bytes(data.replace(OLD_TITLE.encode(), TITLE.encode()))
            expected[name] = sha(path)
        expected.update(profiles(root))
        dll="Display.Driver/nv4_disp.dll"
        updated,changes=patch((root/dll).read_bytes())
        check(changes==json.loads((ROOT/"evidence/rotation64.json").read_bytes()),"rotation delta")
        (root/dll).write_bytes(updated)
        expected[dll]=sha(root/dll)
        listing = root / "SHA256SUMS.txt"
        lines = "".join(f"{v}  {k}\r\n" for k, v in sorted(expected.items()) if k != listing.name)
        listing.write_bytes(lines.encode("utf8"))
        expected[listing.name] = sha(listing)
        for p in [*root.rglob("*"), root]:
            os.utime(p, (epoch, epoch))
        packed = temp / "release.7z"
        print("Verified checkpoint and updated title fields. Compressing.", flush=True)
        subprocess.run(["7z","a","-t7z","-m0=lzma2","-mx=5","-md=32m","-mmt=2",
                        "-mtc=off","-mta=off","-mtr=off",str(packed),"."],
                       cwd=root, check=True, stdout=subprocess.DEVNULL)
        stub = source.read_bytes()
        offset, op, cfg = check_seal(stub, False)
        check(cfg.count(OLD_TITLE) == 3 and cfg.count(OLD_TITLE+" - Experimental") == 1, "SFX labels")
        cfg = cfg.replace(OLD_TITLE+" - Experimental", TITLE).replace(OLD_TITLE, TITLE)
        check(cfg.count(TITLE) == 3 and "E32" not in cfg, "final SFX labels")
        check(cfg.count("setup.exe")==1,"one setup entry")
        cfg=cfg.replace("setup.exe","Forceware.exe")
        result = bytearray(stub[:offset] + cfg.encode("utf8"))
        del stub
        result.extend(packed.read_bytes())
        pack_into("<I", result, op+64, checksum(result, op+64))
        check(check_seal(result, False, "Forceware.exe")[2] == cfg, "SFX integrity")
        stage = temp / out.name
        stage.write_bytes(result)
        del result
        check(extract(stage, temp/"check") == expected, "outer contents")
        cfg_xml = ElementTree.parse(temp/"check/setup.cfg")
        names = [x.get("value") for x in cfg_xml.iter("string") if x.get("name")=="ProductTitle"]
        check(names == [TITLE]*29, "localized product names")
        nested = extract(temp/"check/Display.Driver/NvCplSetupInt.exe", temp/"cpl")
        check(nested == layout["control"], "control panel")
        for folder in [temp/"check", temp/"cpl"]:
            for p in folder.rglob("*"):
                if not p.is_file():continue
                data = p.read_bytes()
                for encoding in ("ascii","utf-16le"):
                    for label in (OLD_TITLE,"XP x64 E32","XP-x64-E32"):
                        check(label.encode(encoding) not in data, p.name)
        changed = {k:v for k,v in expected.items() if v != original.get(k)}
        check(set(changed) == set(REPLACEMENTS) | {listing.name} | EXTRAS | {dll}, "installer changes")
        report = dict(file=out.name, title=TITLE, sha256=sha(stage), bytes=stage.stat().st_size,
                      checkpoint=reference["sha256"], labels=names.count(TITLE),
                      entry="Forceware.exe", xp="XPSetup.cfg", offline="setup.cfg",
                      changed=changed, outer=len(expected), nested=len(nested))
        prior=json.loads((ROOT/"evidence/pre-rotation.json").read_bytes())
        check({k for k,v in changed.items() if prior["changed"].get(k)!=v} ==
              {dll,listing.name,"README-X64.txt"},"unexpected delta from previous package")
        # Export the desktop subset directly from the re-extracted release.
        disk=temp/"disk"
        dd=disk/"Display.Driver"
        dd.mkdir(parents=True)
        base=temp/"check"/"Display.Driver"
        info=json.loads((ROOT/"evidence/package.json").read_bytes())
        info.update(installer=report["sha256"],inf=sha(base/"nv4_dispi.inf"),rotation_issue=34)
        shutil.copyfile(base/"nv4_dispi.inf",dd/"nv4_dispi.inf")
        for name,entry in info["members"].items():
            file=entry["file"]
            if name=="nv4_disp.dll":
                check(entry["stored_sha256"]==changes["source"],"desktop DLL source")
                entry.update(stored_sha256=changes["output"],expanded_sha256=changes["output"])
            check(sha(base/file)==entry["stored_sha256"],"desktop file "+name)
            shutil.copyfile(base/file,dd/file)
        (disk/"package.json").write_text(json.dumps(info,indent=2,sort_keys=True)+"\n")
        archive=destination/"Have-Disk.zip"
        pack_folder(disk,archive,datetime.date.fromisoformat(layout["date"]))
        report["have_disk"]=sha(archive)
        pin = ROOT/"evidence/release-name.json"
        if pin.is_file():check(json.loads(pin.read_bytes()) == report, "reproduction")
        with stage.open("rb") as inp, out.open("xb") as dest:
            shutil.copyfileobj(inp, dest, 1024*1024)
        os.utime(out,(epoch,epoch))
        check(sha(out) == report["sha256"], "output readback")
        print(json.dumps(report, indent=2), flush=True)
        return report

if __name__ == "__main__":
    os.umask(0o077)
    package(Path(sys.argv[1]), Path(sys.argv[2]))
