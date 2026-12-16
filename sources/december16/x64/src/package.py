"""Produce a local, unsigned XP x64 display-only Have Disk package and manifest."""
import argparse,datetime,json,subprocess,re,os,zipfile
from pathlib import Path
from images import PE,check,digest
from models import sections,variants,display
from build import recipe
from pebuild import timestamp,checksum

MAIN="nv4_dispi.inf"
MODELS="NVIDIA_Devices.NTamd64.5.1"
TGT="93c36a6732fd4f1ccd4d080a5554ab1b5b0e9100e4f08a497dc9cd77365bb386"
def span(lines,name):
    i=lines.index("["+name+"]")+1
    j=next((n for n in range(i,len(lines)) if lines[n].strip().startswith("[")),len(lines))
    return i,j

def make_inf(src,dest,stage,date,revision):
    file=src/"x64"/"Display.Driver"/MAIN
    stock=file.read_bytes()
    originals=sections(file)
    check(digest(stock)==recipe("display-files")[MAIN],"XP x64 display input")
    check(digest((src/"target"/"Display.Driver"/MAIN).read_bytes())==TGT,"11-9 INF")
    target={k:v for k,v in display(src,"target")[0].items() if v["inf"]==MAIN}
    check(len(target)==207,"reference display models")
    added=[d for d in target if target[d]["device"]=="1B06" and "&SUBSYS" not in d]
    check(len(added)==1 and target[added[0]]["install"]=="Section021","GP102")
    if stage=="early":
        added=[k for k,d in target.items() if 0x1b00<=int(d['device'],16)<0x1c80]
    if stage=="desktop":added=list(target)
    lines=stock.decode("cp1252").splitlines()
    i,j=span(lines,MODELS)
    lines[i:j]=[f'%{target[k]["token"]}% = {target[k]["install"]}, {k}' for k in added]+[""]
    i,j=span(lines,"Strings")
    labels={line.split("=")[0].strip().lower() for line in lines[i:j]}
    if stage=="desktop":
        # Five stock Quadro / NVS entries use the shorter desktop form in 11-9.
        target_names={r["token"].lower():r["name"] for r in target.values()}
        for k in range(i,j):
            token=lines[k].split("=",1)[0].strip()
            label=target_names.get(token.lower())
            if label and lines[k].partition("=")[2].strip()!='"'+label+'"':
                lines[k]=f'{token} = "{label}"'
    lines[j:j]=[f'{target[k]["token"]} = "{target[k]["name"]}"' for k in added if target[k]["token"].lower() not in labels]+[""]
    fam=variants(originals,"Section012")
    check(len(fam)==5 and not variants(originals,"Section021"),"stock sections")
    for suffix,body in fam.items():
        lines.append("[Section021"+suffix+"]")
        if not suffix:lines.append("NVSupportGFExperienceUDA = 1")
        lines+=body+[""]
    custom=[]
    for s in lines:
        if s.lower().lstrip().startswith(("catalogfile","; timestamp:")):continue
        if re.match(r"^DriverVer\s*=",s,re.I):
            s=f"DriverVer   = {date:%m/%d/%Y}, 10.18.13.8269"
        if s.startswith("DiskID1 ="):
            s=f'DiskID1 = "Forceware 382.69 XP x64 {revision} ({date:%m-%d-%Y})"'
        custom.append(s)
    custom.insert(0,f"; Forceware 382.69 XP x64 {revision} ({date:%m-%d-%Y}). Unsigned experimental port.")
    dest.write_bytes(("\r\n".join(custom)+"\r\n").encode('cp1252'))
    t=sections(dest)
    check(variants(t,"Section021")==dict(fam,**{"":["NVSupportGFExperienceUDA = 1"]+fam[""]}),"native install")
    check("CatalogFile" not in dest.read_text('cp1252'),"stale trust")
    for k,v in originals.items():
        if k not in [MODELS,"Strings","Version"]:check(t[k]==v,"changed native section "+k)
    return {k:dict(target[k],model_section=MODELS) for k in added}

def copied(t):
    files=set()
    for sect,body in variants(t,"Section021").items():
        for line in body:
            k,v=map(str.strip,line.split("=",1))
            if k.lower()!="copyfiles":continue
            check(v in t or v=="nv_syswow64_RS_copyfiles","invalid copy section")
            for row in t.get(v,[]):
                names=row.split(",")
                files.add((names[1] if len(names)>1 and names[1] else names[0]).strip().lower())
    sources={line.split("=")[0].strip().lower() for line in t["SourceDisksFiles"]}
    check(files==sources and len(files)==26,("file coverage",files^sources))
    return sorted(files)

def pack_folder(root,out,when):
    files={p.relative_to(root).as_posix():p for p in root.rglob("*") if p.is_file()}
    with zipfile.ZipFile(out,"x",allowZip64=True) as z:
        for rel,p in sorted(files.items()):
            item=zipfile.ZipInfo(rel,(when.year,when.month,when.day,12,0,0))
            item.create_system=0
            item.external_attr=32
            z.writestr(item,p.read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=5)
    with zipfile.ZipFile(out,"r") as z:
        check(z.namelist()==sorted(files),"archive members")
        for rel,p in files.items():check(z.read(rel)==p.read_bytes(),"archive mismatch "+rel)

def package(src,built,out,rev,archive=None):
    check(re.fullmatch(r"[A-Z][0-9]{2,3}",rev),"revision")
    manifest=json.loads((built/"changes.json").read_text())
    date=datetime.date.fromisoformat(manifest["date"])
    stage=manifest["scope"]
    dd=out/"Display.Driver"
    dd.mkdir(parents=True,exist_ok=False)
    stock=src/"x64"/"Display.Driver"
    expected=make_inf(src,dd/MAIN,stage,date,rev)
    actual,stats=display(out.parent,out.name)
    check(actual==expected,("device routing",actual.keys()^expected.keys(),[k for k in actual.keys()&expected.keys() if actual[k]!=expected[k]][:6]))
    control=sections(dd/MAIN)
    sources=copied(control)
    pins=recipe("display-files")
    changes=manifest['files']
    check(set(changes)<=set(sources),"modules absent from INF")
    inventory={}
    index={k.lower():k for k in pins}
    for name in sources:
        original=index.get(name,index.get(name[:-1]+"_"))
        check(original is not None,"missing stock member "+name)
        b=(stock/original).read_bytes()
        check(digest(b)==pins[original],"unexpected member "+original)
        modified=name in changes
        dst=name if modified else original
        if modified:
            b=(built/name).read_bytes()
            check(digest(b)==changes[name]['sha256'],"build drift")
        value=subprocess.check_output(["7z","x","-so",str(stock/original)]) if not modified and original.endswith("_") else b
        if name.endswith((".dll",".sys")):
            pe=PE(value)
            if modified:
                off=pe.num(60)+24+64
                check(checksum(value,off)==pe.num(off),"file checksum")
        (dd/dst).write_bytes(b)
        inventory[name]=dict(file=dst,stored_sha256=digest(b),expanded_sha256=digest(value),size=len(value),custom=modified)
    meta={"revision":rev,"display_version":"6.14.13.8269","base":"368.81 XP x64","date":str(date),"reference":"382.69-2026-11-09 x86","stage":stage,
          "inf":digest((dd/MAIN).read_bytes()),"models":actual,"members":inventory,"install":"Select Display.Driver\\nv4_dispi.inf in the XP x64 Update Driver wizard. Unsigned engineering build."}
    (out/"package.json").write_text(json.dumps(meta,indent=2,sort_keys=True)+"\n")
    for path in sorted(out.rglob("*"),reverse=True):os.utime(path,(timestamp(date),)*2)
    if archive:pack_folder(out,archive,date)
    print(rev,stage,stats,len(sources),"files",len(changes),"modified")
    return meta

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    for k in ("source","built","out"):ap.add_argument(k,type=Path)
    ap.add_argument("revision")
    ap.add_argument("--zip",type=Path)
    a=ap.parse_args()
    package(a.source,a.built,a.out,a.revision,a.zip)
