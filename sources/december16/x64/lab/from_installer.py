"""Prepare a Have Disk path from the verified self-extracting setup file.

Use only the files named by the main desktop INF. Preserve their original case,
compression and names. Attribute both the core tests and the embedded Control
Panel tests to the exact, independently extracted files on the test disc.
"""
import sys,os,shutil,subprocess,json,datetime
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(BASE/"src"),str(BASE/"tests")]
from package import copied,pack_folder,MAIN
from images import check,PE,digest,INPUTS
from models import display,sections
from sfx import sha,inventory
from build import recipe
import panel_verify

def prepare(full,root,components,records,out,archive,tests):
    row=json.loads((full/"installer.json").read_text())
    meta=json.loads((full/"layout.json").read_text())
    check(row["reextracted"] and row["layout"]==sha(full/"layout.json"),"installer manifest")
    check(row["sha256"]==sha(full/row["file"]),"installer file")
    check(meta["base"]==INPUTS["x64"] and meta["reference"]==INPUTS["target"],"pins")
    check(inventory(full/"outer-check")==meta["package"] and len(meta["package"])==631,"outer SFX")
    check(inventory(full/"nested-check")==meta["control"] and len(meta["control"])==472,"panel SFX")
    core=json.loads(records.read_text())
    check(core["scope"]=="desktop" and len(core["files"])==10,"desktop tests")
    panel=panel_verify.verify(root,components)
    comp=recipe("delivery")["modules"]
    linked={k:sha(components/k) for k in comp}
    for name,entry in comp.items():
        source=meta["display_modules"] if entry["group"]=="Outer" else meta["control"]
        check(source[name]==linked[name],"component mismatch "+name)
    outer={k:v for k,v in linked.items() if comp[k]["group"]=="Outer"}
    check(meta["display_modules"]=={**core["files"],**outer},"core or component coverage")
    day=datetime.date.fromisoformat(meta["date"])
    dd=full/"outer-check/Display.Driver"
    check(sha(dd/MAIN)==meta["display_inf"],"INF digest")
    models,stats=display(full,"outer-check")
    check(stats==meta["models"],"device count")
    models={k:v for k,v in models.items() if v["inf"]==MAIN}
    sources=copied(sections(dd/MAIN))
    originals={k.lower():v for k,v in recipe("display-files").items()}
    store={p.name.lower():p for p in dd.iterdir() if p.is_file()}
    check(len(store)==74,"name collision")
    folder=out/"Display.Driver"
    folder.mkdir(parents=True,exist_ok=False)
    shutil.copyfile(dd/MAIN,folder/MAIN)
    contents={}
    custom={k.lower() for k in meta["display_modules"]}&set(sources)|{"nvcplsetupint.exe"}
    check(len(custom)==18 and len(models)==207,"probe coverage")
    for key in sorted(sources):
        p=store.get(key,store.get(key[:-1]+"_"))
        check(p is not None,"no source "+key)
        if key not in custom:check(sha(p)==originals[p.name.lower()],"stock source "+key)
        elif key.endswith((".dll",".sys")):PE(p.read_bytes())
        data=subprocess.check_output(["7z","x","-so",str(p)]) if p.name.endswith("_") else p.read_bytes()
        dest=folder/p.name
        shutil.copyfile(p,dest)
        check(sha(dest)==sha(p),"copied source "+key)
        contents[key]=dict(file=p.name,stored_sha256=sha(p),expanded_sha256=digest(data),size=len(data),custom=key in custom)
    info=dict(revision=meta["variant"],display_version="6.14.13.8269",base="368.81 XP x64",date=meta["date"],
              reference="382.69-2026-11-09 x86",stage=core["scope"],installer=row["sha256"],inf=meta["display_inf"],
              models=models,members=contents,install="Use Display.Driver\\nv4_dispi.inf on XP Professional x64 SP2. Unsigned test build.")
    (out/"package.json").write_text(json.dumps(info,indent=2,sort_keys=True)+"\n")
    pack_folder(out,archive,day)
    evidence=dict(core,core_files=core["files"],panel=panel,installer=row["sha256"],components=linked,
                  files={k:v["expanded_sha256"] for k,v in contents.items() if v["custom"]})
    check(set(evidence["core_files"].items())<=set(evidence["files"].items()),"untested core binaries")
    tests.write_text(json.dumps(evidence,indent=2,sort_keys=True)+"\n")
    print(meta["variant"],len(models),"IDs",len(contents),"files",len(custom),"updated",sha(archive))
if __name__=="__main__":
    os.umask(0o077)
    prepare(*map(Path,sys.argv[1:]))
