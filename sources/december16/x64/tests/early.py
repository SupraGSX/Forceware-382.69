"""Early GP102/104/106 resource providers in an emulator, using exact data in RAM.

Only native host constructors, mock reads and descriptor queries execute.
No Windows or firmware image is written. No firmware, bus access or GPU executes.
"""

import json
import subprocess
import tempfile
import sys
from pathlib import Path
from struct import pack, unpack

import unicorn as uc
from images import core, check, digest
from fixtures import CPU
from providers import registration, decode, OBJECTS, DIES, slots, payloads, unpack_resource

def identity(c, chip):
    c.w(c.mem, bytes(0x8000))
    word = chip << 20
    decode(c, word, word)


def compare_vpr(c, native, ref, entry, allowed):
    # All possible combinations of the three status bits. Calls use the original
    # x64 lookup with a synthetic read callback. Null output tests exercise the
    # normal native error branch without substituting a successful result.
    read = c.mem + 0x14500
    c.w(read, b"\xc3")
    regs = [0x21E50, 0x21E54, 0x21E4C]
    calls = []

    def read_model(u, pc, n, unused):
        r = c.rr(c.regs[3])
        calls.append(r)
        c.rw(c.ax, 0x10120000 + ((mask >> regs.index(r)) & 1))

    handle = c.u.hook_add(uc.UC_HOOK_CODE, read_model, begin=read, end=read)
    reports = []

    def report(u, pc, n, unused):
        # The stateful notification callback on native invalid arguments is
        # modeled, while the actual caller sets and returns its own error code.
        sp = c.rr(c.sp)
        check(
            c.ptr(sp) == c.base + 0x3295D6 and c.rr(c.regs[0]) == 0 and c.rr(c.regs[1]) == 1,
            "error notification",
        )
        reports.append(1)
        c.rw(c.ax, 0x55555555)
        c.rw(c.ip, c.ptr(sp))
        c.rw(c.sp, sp + 8)

    notification = c.u.hook_add(uc.UC_HOOK_CODE, report, begin=c.base + 0x615D0, end=c.base + 0x615D0)
    count = bad = changed = 0
    output = c.mem + 0xC000
    sentinel = b"\x5a" * 96
    original = int(native["entry_rva"], 16)
    check(original == 0x329480, "selector address")
    try:
        for chip in [0x124, 0x130, 0x132, 0x134, 0x136, 0x137, 0x138, 0x1FF]:
            identity(c, chip)
            c.w(c.mem + 0x3B8, pack("<Q", read))
            for mask in range(8):
                for missing in [-1, 0, 1, 2, 3, 4, 5]:
                    args = [output + i * 16 if i != missing else 0 for i in range(6)]

                    def select(address):
                        calls.clear()
                        reports.clear()
                        c.w(output, sentinel)
                        status = c.call(address, c.mem, *args)
                        check(
                            calls == regs and len(reports) == int(missing != -1),
                            "read order and failure callback",
                        )
                        return status, c.r(output, 96)

                    status, a = select(original)
                    trial, b = select(entry)
                    check(status == trial, "status changed")
                    count += 1
                    if missing != -1:
                        check(status == 0x3D and a == b == sentinel, "native rejection")
                        bad += 1
                        continue
                    check(status == 0, "selector result")
                    if not mask or chip not in allowed:
                        check(a == b, "native result changed")
                    else:
                        changed += 1
                        for j, item in enumerate(ref["nonzero"]):
                            ptr = c.ptr(output + 16 * j)
                            check(c.r(output + 16 * j + 8, 8) == sentinel[:8], "output canary")
                            check(digest(c.r(ptr, item["size"])) == item["sha256"], "nonzero VPR")
    finally:
        c.u.hook_del(handle)
        c.u.hook_del(notification)
    check((count, bad, changed) == (448, 384, 7*len(allowed)), "coverage")
    return dict(
        cases=count,
        unchanged_errors=bad,
        unchanged_success=count - bad - changed,
        translated_success=changed,
        mismatches=0,
    )
