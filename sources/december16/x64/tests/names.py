"""In-memory XP64 name table trial. Evidence is text and numbers, never a modified PE."""

import json
import sys
from pathlib import Path
from struct import pack

from fixtures import CPU, name_query, records
from images import check, core


def transplant(c, target):
    check(c.wide, "AMD64 only")
    dest = 0x2000000
    c.u.mem_map(c.base + dest, 0x20000)
    pool = c.base + dest + 0x5000
    names = records(target, "target")
    reference = CPU(target, False)
    # Stored name bytes vary by build. Compare public names as returned by the RM.
    # For changed names the stock reader itself supports an ordinary ASCII string.
    replaced = []
    pointers = 0
    for i, (dev, sub) in enumerate(names):
        ptrs = []
        for j in [1, 2]:
            want = name_query(reference, dev, sub, j == 2)[1]
            old = name_query(c, dev, sub, j == 2)[1]
            addr = c.ptr(c.base + 0x854070 + (3 * i + j) * 8) if i < 640 else 0
            if not addr or old != want:
                s = want.encode("ascii")
                if not replaced or replaced[-1] != i:
                    replaced.append(i)
                addr = pool
                c.w(addr, s + b"\0")
                pool += len(s) + 1
                pointers += 1
            ptrs.append(addr)
        c.w(c.base + dest + 24 * i, pack("<HH4xQQ", dev, sub, *ptrs))
    check(len(replaced) == 20 and pool < c.base + dest + 0x20000, "unexpected string delta")
    # Five RIP-relative references (the two key scans address fields at -2 and +0).
    # Three native bounds count rows, unlike the x86 byte limits.
    leas = {0x15ABC2: 0, 0x15AC23: 2, 0x15AC6A: 8, 0x15ACB2: 2, 0x15ACF4: 16}
    for site, field in leas.items():
        check(
            c.p.raw(site, 3) == b"\x48\x8d\x05"
            and site + 7 + c.p.num(site + 3, "<i") == 0x854070 + field,
            "table reference",
        )
        c.w(c.base + site + 3, pack("<i", dest + field - site - 7))
    bounds = [0x15ABDF, 0x15AC50, 0x15ACDE]
    for site in bounds:
        check(c.i(c.base + site) == 640, "unexpected capacity")
        c.w(c.base + site, pack("<I", 650))
    c.u.ctl_flush_tb()
    return dict(
        new_or_changed_rows=len(replaced),
        new_string_references=pointers,
        rip_sites=[hex(z) for z in leas],
        bound_immediates=[hex(z) for z in bounds],
    )


def identifiers(p):
    addr, stride = (0x858170, 24) if p.ptr == 8 else (0xB84E68, 16)
    return [p.num(addr + i * stride, "<H") for i in range(623)]


def test_names(root):
    stock = core(root, "x64", "sys")
    target = core(root, "target", "sys")
    keys = records(target, "target")
    check(identifiers(stock) == identifiers(target), "OEM keys")
    extra = sorted(set(identifiers(stock)) - {d for d, s in keys})
    tests = keys + [(i, 0xFFFF) for i in extra] + [(0xFFFF, 0), (0x1B06, 0x1234), (0x1D01, 0xFFFF)]
    out = dict(
        scope="Simulated primary table address/count changes only. All three original routines execute against a separate emulator allocation. Secondary table remains stock.",
        runs=[],
    )
    for moved in [False, True]:
        x, c = CPU(target, moved), CPU(stock, moved)
        meta = transplant(c, target)
        for dev, sub in tests:
            check(x.call(0x547A40, dev) == c.call(0x15ABC0, dev), "existence result")
            for long_name in (False, True):
                want = name_query(x, dev, sub, long_name)
                got = name_query(c, dev, sub, long_name)
                check(got == want, ("name mismatch", dev, sub, long_name, got, want))
        out["runs"].append(
            dict(
                meta,
                base=hex(c.base),
                primary_keys=len(keys),
                secondary_only_ids=len(extra),
                test_inputs=len(tests),
                calls_per_architecture=3 * len(tests),
                mismatches=0,
                example_1b06=name_query(c, 0x1B06, 0, False)[1],
            )
        )
    return out


if __name__ == "__main__":
    print(json.dumps(test_names(Path(sys.argv[1])), indent=2))
