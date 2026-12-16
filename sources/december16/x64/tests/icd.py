"""Probe both NV OpenGL display class decisions in emulation. No installed ICD required."""

import json
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path
from struct import pack

from fixtures import CPU
from images import PE, check, member
from unicorn.x86_const import (
    UC_X86_REG_EAX,
    UC_X86_REG_ESI,
    UC_X86_REG_RBX,
    UC_X86_REG_RSI,
)

# image, name, expanded file digest, class table, create site, release site, context count, shared search
ICDS = {
    "x86": (
        "x86",
        "nvoglnt.dll",
        "2cadb8c97201263c0e64cfd0098ddc1f7bd33d8437d27193197468999943c743",
        0xFFA27C,
        0x996249,
        0x9963CB,
        0x404,
        0xA41E20,
    ),
    "target": (
        "target",
        "nvoglnt.dll",
        "1c4b87cf3564bf4745e099b916c593746f29fba4563feb3fab35eed36db9e7c6",
        0xFFA27C,
        0x996249,
        0x9963CB,
        0x404,
        0xA41E20,
    ),
    "wow": (
        "x64",
        "nvogl32.dll",
        "022ff0ed2ae7defabe1a06f14577d1b3892a0dcffdf7c25e8ab31b613ef8f0d3",
        0x10052B4,
        0x99AAB9,
        0x99A23B,
        0x604,
        0xA47D10,
    ),
    "native": (
        "x64",
        "nvoglnt.dll",
        "6efdf5011f4f2d942baf2899bc96851a2df3fb6f57518121659d3dbde54d66ae",
        0x187AB98,
        0xED408C,
        0xED4285,
        0x724,
        0xFF4050,
    ),
}
ORDER = (0x9870, 0x9770, 0x9570, 0x9470, 0x9270, 0x9170, 0x9070, 0x8570, 0x8370, 0x8870, 0x8270, 0x5070)


def query(c, index, vector, n=None, null=False, stop_before=False):
    count = len(vector) if n is None else n
    where = c.mem + 0x5000
    c.w(where, pack("<%dI" % len(vector), *vector))
    c.w(c.mem + c.off, pack("<I", count & 0xFFFFFFFF) + pack(c.p.fm, 0 if null else where))
    site = c.sites[index]
    call = site + (16 if c.wide else 8)
    stop = call if stop_before else call + (5 if c.wide else 8)
    stack = c.top - 8
    c.rw(c.sp, stack)
    if c.wide:
        c.rw(c.regs[0], 0)
    c.rw(([UC_X86_REG_RBX, UC_X86_REG_RSI][index] if c.wide else UC_X86_REG_ESI), c.mem)
    c.u.emu_start(c.base + site, c.base + stop, count=500000)
    check(c.rr(c.ip) == c.base + stop, ("ICD exit", hex(site), hex(c.rr(c.ip) - c.base)))
    sp = c.rr(c.sp)
    check(sp == stack - (12 if stop_before and not c.wide else 0), "ICD stack imbalance")
    if stop_before:
        obj, pref, total = [c.rr(i) for i in c.regs[:3]] if c.wide else [c.i(sp + i) for i in (0, 4, 8)]
        check(obj == c.mem and total in (11, 12), "invalid list arguments")
        check(c.r(pref, total * 4) == pack("<%dI" % total, *ORDER[12 - total :]), "wrong class list")
        if total == 11:
            check(pref == c.base + c.stock, "original list pointer")
        return total
    return c.rr(UC_X86_REG_EAX)


def test_icd(root):
    images = {label: PE(member(root, *args[:2])) for label, args in ICDS.items()}
    summary = dict(
        scope="OpenGL create and release argument setup, through the original class search. Invalid vector checks stop before the stock search. No I/O or actual object lifetime.",
        sites={},
        runs=[],
    )
    for label, (_, name, sha, stock, a, b, offset, fn) in ICDS.items():
        summary["sites"][label] = dict(
            file=name,
            sha256=sha,
            stock_list=hex(stock),
            create=hex(a),
            release=hex(b),
            count_field=hex(offset),
            vector_field=hex(offset + 4),
            search=hex(fn),
        )
    for moved in (False, True):
        runs = []
        for name, image in images.items():
            for trial in [False, True] if name in ("wow", "native") else [False]:
                c = setup(image, name, moved, trial)
                expanded = trial or name == "target"
                expected_order = ORDER if expanded else ORDER[1:]
                for bits in range(4096):
                    # Reversed order exercises priority rather than the order reported by the GPU.
                    vec = [x for i, x in enumerate(reversed(ORDER)) if bits & (1 << i)]
                    want = next((x for x in expected_order if x in vec), 0)
                    for index in [0, 1]:
                        got = query(c, index, vec)
                        check(got == want, (name, trial, bits, index, hex(got), hex(want)))
                # Unknown values, duplicates, and a Pascal match at the vector's last allowed entry.
                for vec in [[0xDEAD], [0x5070, 0x9870, 0x9870, 0x9770], [0xDEAD] * 4095 + [0x9870]]:
                    for index in [0, 1]:
                        check(
                            query(c, index, vec) == next((x for x in expected_order if x in vec), 0),
                            "ICD edge case",
                        )
                c.stop_at([x + (16 if c.wide else 8) for x in c.sites])
                c.u.ctl_flush_tb()
                for count, null in [
                    (0, False),
                    (-1, False),
                    (4097, False),
                    (1, True),
                    (1, False),
                    (4096, False),
                ]:
                    for index in [0, 1]:
                        vec = [0x9870] + [0] * 4095
                        n = query(c, index, vec, n=count, null=null, stop_before=True)
                        check(
                            n == (12 if expanded and 0 < count <= 4096 and not null else 11),
                            "invalid ICD guard",
                        )
                runs.append(
                    dict(
                        image=name,
                        trial=trial,
                        base=hex(c.base),
                        sets_per_site=4096,
                        sites=2,
                        extra_vectors_per_site=3,
                        argument_guards_per_site=6,
                        mismatches=0,
                        pascal_alone="0x9870" if expanded else "0x0",
                    )
                )
                del c
        summary["runs"].append(runs)
    return summary


if __name__ == "__main__":
    print(json.dumps(test_icd(Path(sys.argv[1])), indent=2))
