"""Compare E32 with stock AMD64 and the 11-9 release with stock x86.

All primary mode data stays native. Extension rows, branch results and
allocation behavior are compared between architectures. No physical writes.
With an optional local list of sample paths the report remains aggregate-only.
"""
from pathlib import Path
import json,sys
from collections import Counter
from images import PE,check,core
from edid import Monitor,field_diff,synthetic,base_edid,fix,cta
from edid_length_cases import LegacyBlockRead

def samples(paths):
    selected=set()
    for p in paths:
        if not p.is_file() or p.stat().st_size>2048:continue
        b=p.read_bytes()
        if len(b)<128 or b[:8]!=bytes.fromhex("00ffffffffffff00"):continue
        size=(1+b[126])*128
        if size>len(b) or any(sum(b[i:i+128])%256 for i in range(0,size,128)):continue
        selected.add(b[:size])
    check(bool(selected),"missing sample set")
    return sorted(selected)

def grouped():
    # One full list of standard timings for each refresh/aspect combination.
    # Vary the order so an added VIC can overlap a standard resolution.
    for aspect in range(4):
        for hz in range(60,124):
            b=bytearray(base_edid(1))
            widths=[640,800,1024,1152,1280,1440,1600,1920]
            k=hz%8
            for n,w in enumerate(widths[k:]+widths[:k]):
                b[38+n*2:40+n*2]=bytes([w//8-31,(aspect<<6)|(hz-60)])
            yield fix(b)+cta(16,31,63,89,90,97,107)

def trial(images,meta,records,moved):
    a,b,c,d=images
    sa=Monitor(a,moved,stock=True)
    sb=Monitor(b,moved,stock=True)
    x=Monitor(c,moved)
    y=Monitor(d,moved)
    real=LegacyBlockRead(c,moved,meta)
    native=LegacyBlockRead(d,moved,meta)
    altered=extras=gained=0
    differences=[]
    reported=Counter()
    for i,data in enumerate(records):
        oldx=sa.measure(data,False)
        oldy=sb.measure(data,False)
        ax=x.measure(data,False)
        ay=y.measure(data,False)
        check(oldx==ax and oldy==ay,("primary code differs from stock",i))
        diff=field_diff(oldx,oldy)
        differences.extend(diff)
        altered+=bool(diff)
        n=ax[1][0]
        end=4+84*n
        for fail in (False,True):
            u=x.measure(data,True,fail)
            v=y.measure(data,True,fail)
            for before,after in ((ax,u),(ay,v)):
                check(before[0]==after[0] and after[1][0]>=n and before[1][4:end]==after[1][4:end],("stock row changed",i))
                if fail:check(before[:2]==after[:2],("allocation fallback",i))
            check(u[0]==v[0] and u[1][:4]==v[1][:4] and u[1][end:]==v[1][end:] and u[2]==v[2],("timing extension differs",i,fail))
            copied=real.blocks(data,0x31 if fail else 0)
            check(copied==native.blocks(data,0x31 if fail else 0),("reported legacy length",i))
            if not fail:
                gained+=u[1][0]>n
                extras+=u[1][0]-n
                reported[copied]+=1
    answer=dict(records=len(records),stock_x86_compared=len(records),stock_amd64_compared=len(records),
                architecture_differences=altered,stock_different_rows=len(differences),
                records_gaining_modes=gained,added_rows=extras,replaced_rows=0,added_row_differences=0,
                reported_lengths={str(k):v for k,v in sorted(reported.items())},
                mode_comparisons=len(records)*2,readback_comparisons=len(records)*2)
    for name,field in (("clock_delta_10khz","pixel_clock_10khz_x86_x64"),("refresh_delta_millihz","refresh_millihz_x86_x64")):
        delta=[row[field][0]-row[field][1] for row in differences]
        answer[name]=[min(delta),max(delta)] if delta else []
    return answer

def emit(root,driver,dest,local=None):
    name="nv4_mini.sys"
    meta=json.loads((driver/"changes.json").read_bytes())["files"][name]
    images=[core(root,k,"sys") for k in ("x86","x64","target")]+[PE((driver/name).read_bytes())]
    check(images[-1].sha==meta["sha256"],"driver digest")
    report={"miniport":meta["sha256"],"load_addresses":["preferred","relocated"]}
    suites={"one_standard_timing":synthetic(),"eight_standard_timings":list(grouped())}
    if local is not None:suites={"local_samples":samples(local)}
    for label,rows in suites.items():
        base=trial(images,meta,rows,False)
        print(label,base,flush=True)
        moved=trial(images,meta,rows,True)
        check(moved==base,"timing results changed after relocation")
        if label=="one_standard_timing":
            check(base["added_rows"]==1152 and base["architecture_differences"]==171 and
                  base["clock_delta_10khz"]==[1,1] and base["refresh_delta_millihz"]==[2,35],"primary deltas")
        report[label]=base
    dest.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")

if __name__=="__main__":
    emit(*map(Path,sys.argv[1:4]),list(map(Path,sys.argv[4:])) or None)
