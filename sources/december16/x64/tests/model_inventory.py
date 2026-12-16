"""Account for every hardware ID and the stock platform differences."""
from pathlib import Path
import csv
from models import display
from images import check

def emit(root,out,dest):
    stock64,stock32,reference=[display(root,n)[0] for n in ("x64","x86","target")]
    result=display(out,"package")[0]
    baseline_only=stock32.keys()-stock64.keys()
    added=reference.keys()-stock32.keys()
    same=stock64.keys()&stock32.keys()
    renamed={k for k in same if stock32[k]["name"]!=reference[k]["name"]}
    token={k for k in same if stock32[k]["token"]!=reference[k]["token"]}
    check(len(result)==2004 and len(reference)==2029,"package model counts")
    check(len(added)==39 and result.keys()-stock64.keys()==added,"all November additions")
    check(added=={k for k in added if reference[k]["inf"]=="nv4_dispi.inf"},"desktop additions")
    check(len(renamed)==5 and len(token)==13,"model label changes")
    check(len(baseline_only)==25 and baseline_only==reference.keys()-result.keys(),"stock x86-only IDs")
    check(stock64.keys()<=stock32.keys()<=reference.keys() and stock64.keys()<=result.keys()<=reference.keys(),"list membership")
    fields=["hardware_id","model","inf","section_x64","section_x86","change","test_scope"]
    rows=[]
    for k in sorted(reference):
        ref=reference[k]
        base=stock64.get(k)
        live=result.get(k)
        active=live is not None
        if k not in added:
            check(ref["install"]==stock32[k]["install"] and ref["inf"]==stock32[k]["inf"],"unexpected x86 reroute")
        if not active:
            check(ref==stock32[k],"changed unsupported x86 OEM")
            status="x86 stock only"
        else:
            check(all(live[f]==ref[f] for f in ("name","device","inf")),"name or placement "+k)
            if base:
                check(base["install"]==live["install"],"existing native section "+k)
            if k in token or k in added:check(live["token"]==ref["token"],"model token "+k)
            if k in added:status="added"
            elif k in renamed:status="name updated"
            elif k in token:status="token updated"
            else:status="retained"
        if not active:scope="omitted from x64"
        elif k==r"PCI\VEN_10DE&DEV_1B06":scope="GTX 1080 Ti hardware and INF ranking"
        elif live["inf"]=="nv4_dispi.inf":scope="INF ranking"
        else:scope="file comparison"
        rows.append([k,ref["name"],ref["inf"],live["install"] if active else "",ref["install"],status,scope])
    check(sum(1 for a in rows if a[3] and a[3]!=a[4])==71,"platform install section numbering")
    with dest.open("w",encoding="utf8",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow(fields)
        w.writerows(rows)
    print("All 39 additions, five changed names, 13 token changes and 25 stock x86-only mappings accounted for")
