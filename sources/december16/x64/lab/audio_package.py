"""Export the audio folder exactly as it was tested on the x64 CD."""
import sys,json,datetime,shutil,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from package import pack_folder
from images import check
from sfx import sha,inventory

def build(full,zip_path):
    report=json.loads((full/"installer.json").read_text())
    plan=json.loads((full/"layout.json").read_text())
    check(sha(full/"layout.json")==report["layout"] and report["reextracted"],"unverified image")
    sub={k[8:]:v for k,v in plan["package"].items() if k.startswith("HDAudio/")}
    folder=full/"outer-check/HDAudio"
    check(inventory(folder)==sub and len(sub)==13,"original audio inventory")
    check({"nvhda64.sys","nvhdap64.dll","nvhdagenco64.dll","nvhda.inf"}<=set(sub),"audio payload")
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        shutil.copytree(folder,d/"HDAudio")
        check(inventory(d/"HDAudio")==sub,"staging")
        pack_folder(d,zip_path,datetime.date.fromisoformat(plan["date"]))
    print("Audio archive",len(sub),"verified files",sha(zip_path))
if __name__=="__main__":build(*map(Path,sys.argv[1:]))
