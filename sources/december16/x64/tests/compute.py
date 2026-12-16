"""Compare one Pascal configuration routine in CUDA and OpenCL, with no device."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from struct import pack, unpack

from fixtures import CPU
from images import PE, check, member, text_section

# stock x86, WOW64, stock AMD64, modified x86
PINS = {
    "nvcuda": (
        0x84C4A0,
        0x9530C0,
        "92f7ce5da72c5d5981c84bdcdd54e6bd528484224ad2c70751902100dfed98b4",
        "c257478b532cd0ed6f9f2cb1f926103882d112bf24e1c7e7d7722ea97618d7fb",
        "6b930cadd50ad898d303a72111a68b5e20e3f878d8da7128a374c023705a00d0",
        "5a7c3da5c5c68295ab4764518a040501be627b4bd27106aad742cbe904113290",
    ),
    "nvopencl": (
        0x871AB0,
        0x97E640,
        "938a7dde9cd1ff4d6308f8ebdb8be1a60c3583b60b9ce2bae841c23fed9010bc",
        "128af957c33a047586929f862f4be7207571391c7fa871561142774ffb3740bd",
        "cc265a050063dc8f16bd07b3feaf6f0fdd4cf84971ad51464bdb4af4c8d3f786",
        "d8b8b0c5d4d0a102de547a7fcfdff0d53c2117772779a5d2d2b22443bb1de60f",
    ),
}


def run(c, entry, chip):
    c.w(c.mem, bytes(0x4000))
    c.w(c.mem + 0xC20, pack("<Q", chip))
    c.prepare(c.mem)
    before = [c.rr(r) for r in c.nonvol]
    check(c.run(entry) == c.end and c.rr(c.sp) == c.top + c.p.ptr, "return convention")  # x86 cdecl
    check(before == [c.rr(r) for r in c.nonvol], "nonvolatile changed")
    check(unpack("<Q", c.r(c.mem + 0xC20, 8))[0] == chip, "chip overwritten")
    extra = 8 if c.wide else 0
    result = dict(
        status=hex(c.rr(c.ax) & 0xFFFFFFFF),
        version=[c.i(c.mem + i) for i in [0xC2C, 0xC30]],
        classes=[hex(c.i(c.mem + i)) for i in [0xC38, 0xC44]],
        limits=[c.i(c.mem + extra + i) for i in [0xCB8, 0xCFC, 0xE9C]],
        product=c.i(c.mem + extra + 0xD00),
        factor=c.i(c.mem + extra + 0xD04),
        distribution=list(unpack("<8I", c.r(c.mem + extra + 0xCBC, 32))),
    )
    start = c.mem + (0xFD0 if c.wide else 0xF88)
    refs = [c.ptr(start + i * c.p.ptr) for i in range(2)]
    if not int(result["status"], 16):
        check(all(c.base <= a < c.base + c.p.size for a in refs), "native configuration pointer")
    return result, [hex(a - c.base) if a else None for a in refs]


def validate(root,out):
    result={}
    chips=[*range(512),0xffffffff,0x100000137,0x100000138,0xffffffff00000138,0xffffffffffffffff]
    for name,(a,b,sp,wp,np,tp) in PINS.items():
        binaries=[PE(member(root,label,name+bits+".dll")) for label,bits in [("x64","32"),("x64","64"),("target","32")]]
        check([p.sha for p in binaries]==[wp,np,tp],"reference modules")
        built=[PE((out/(name+bits+".dll")).read_bytes()) for bits in ("32","64")]
        prior=None
        for moved in (False,True):
            cases=[]
            for p in binaries+built:
                c=CPU(p,moved)
                cases.append({chip:run(c,b if c.wide else a,chip) for chip in chips})
                del c
            check(prior is None or cases==prior,"rebase changed branch or pointers")
            prior=cases
            changed=[]
            wow,native,ref,w,n=cases
            for chip in chips:
                check(wow[chip][0]==native[chip][0],"stock "+hex(chip))
                check(ref[chip]==w[chip] and ref[chip][0]==n[chip][0],"capability "+hex(chip))
                check(n[chip][1]==native[0x137 if chip==0x138 else chip][1],"pointer contract")
                if wow[chip][0]!=ref[chip][0]:changed.append(chip)
            check(changed==[0x138],"unexpected compute target")
        result[name]=dict(cases_per_base=len(chips),bases=2,changed=hex(changed[0]),sha256=[p.sha for p in built],gp108=n[0x138][0])
    return result
if __name__=="__main__":
    print(json.dumps(validate(Path(sys.argv[1]),Path(sys.argv[2])),indent=2))
