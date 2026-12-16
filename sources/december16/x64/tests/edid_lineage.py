"""Reproduce legacy EDID size reporting on synthetic, checksum-valid blocks.

The main comparison uses both 368.81 inputs, November 9 x86 and the current
AMD64 build. Earlier AMD64 test images are optional, private inputs.
"""
import csv,json
from pathlib import Path
from images import core,check,PE
from edid import base_edid,fix,cta,displayid
from edid_length_cases import LegacyBlockRead

def record(rev,n):
    buf=bytearray(base_edid(n))
    buf[18:20]=bytes((1,rev))
    ext=b"".join(displayid() if k%2 else cta(97) for k in range(n))
    return fix(buf)+ext

def trial(name,image,meta,corrected,moved):
    test=LegacyBlockRead(image,moved,meta)
    rows=[]
    for rev in (2,3,4):
        for count in range(32):
            data=record(rev,count)
            copied=min(len(data),256)
            actual=test.blocks(data)
            check(test.events==[copied],"copy length")
            check(test.blocks(data,0x31)==0xbeef,"error handling")
            want=256 if rev>=3 and (count>0 if corrected else count==1) else 128
            check(actual==want,(name,rev,count,actual,want))
            rows.append(dict(image=name,revision="1."+str(rev),extension_count=count,
                             supplied=len(data),copied=copied,reported=actual,sha256=image.sha))
    return rows

def emit(root,driver,dest,earlier=None):
    meta=json.loads((driver/"changes.json").read_bytes())["files"]["nv4_mini.sys"]
    images=[("stock-x86",core(root,"x86","sys"),False),("stock-x64",core(root,"x64","sys"),False),
            ("11-09-x86",core(root,"target","sys"),True)]
    if earlier:
        for label,path in zip(("E30","E31"),earlier):
            images.append((label,PE(Path(path).read_bytes()),label=="E31"))
    images.append(("E32",PE((driver/"nv4_mini.sys").read_bytes()),True))
    check(images[-1][1].sha==meta["sha256"],"current miniport")
    result=[]
    for name,image,fixed in images:
        data=trial(name,image,meta,fixed,False)
        check(data==trial(name,image,meta,fixed,True),"relocated EDID path")
        result+=data
    with dest.open("w",newline="",encoding="ascii") as f:
        writer=csv.DictWriter(f,fieldnames=list(result[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(result)
    print("Compared legacy EDID copy counts and reported sizes in",len(images),"images at two bases")
