"""Compare native XPDM class choices. The experimental logic exists only in Unicorn RAM."""

import json
import sys
from collections import Counter
from pathlib import Path
from struct import pack

from fixtures import CPU
from images import check, core
from unicorn.x86_const import (
    UC_X86_REG_EAX,
    UC_X86_REG_EDX,
    UC_X86_REG_ESI,
    UC_X86_REG_R10,
)


def producer(c):
    # Enter the native x64 supported-class scan with one or two known classes.
    obj, req, vec = c.mem, c.mem + 0x4200, c.mem + 0x4800
    got = {}
    for classes, expected in [
        ([0x9870], 0x80000),
        ([0x9770], 0x100000),
        ([0x9570], 0x200000),
        ([0x9470], 0x400000),
        ([0x9570, 0x9870], 0x80000),
        ([0x9270], 0x1000000),
    ]:
        c.w(obj + 0x1148, pack("<I", 0))
        c.w(req, pack("<IQ", len(classes), vec))
        c.w(vec, b"".join(pack("<I", v) for v in classes))
        c.prepare(obj, 0, 0, req)
        c.rw(UC_X86_REG_R10, 0)
        check(c.run(0xE5664, 0xE5A40) == c.base + 0xE5A40, "class scan did not reach common join")
        val = c.i(obj + 0x1148)
        check(val == expected, ("unexpected mask", classes, hex(val)))
        got[",".join(hex(k) for k in classes)] = hex(val)
    return got


def make(p, relocated, variant):
    c = CPU(p, relocated)
    c.w(c.base + (0x983EB8 if c.wide else 0x2FC734), pack(p.fm, c.mem))
    c.w(c.mem + 0x6000 + (0x228 if c.wide else 0x1E8), pack(p.fm, c.mem + 0x7000))
    # Success stops just ahead of the native request. Failure returns through native code.
    c.stop_at([0xCF1EF, 0xD1C92] if c.wide else [0xA4E84, 0xA4EBF, 0xA708E])
    return c


def choose(c, mask, root):
    obj = c.mem + 0x6000
    c.w(c.mem + (0x1148 if c.wide else 0xF48), pack("<I", mask))
    c.w(obj, b"\0" * 8)
    c.prepare(obj) if c.wide else c.prepare()
    if not c.wide:
        c.rw(UC_X86_REG_EAX if root else UC_X86_REG_ESI, obj)
    entry = (0xCF020 if root else 0xD1BB0) if c.wide else (0xA4DF0 if root else 0xA6FB0)
    exitpc = c.run(entry)
    sp = c.rr(c.sp)
    if exitpc == c.end:
        check(c.rr(c.ax) == 0x22 and sp == c.top + c.p.ptr, ("native rejection", hex(entry)))
        return None
    where = exitpc - c.base
    check(where in c.stops, ("unexpected stop", hex(where)))
    if c.wide:
        check(sp % 16 == 0, "call stack misaligned")
        if root:
            check(where == 0xCF1EF and c.rr(UC_X86_REG_EDX) == 0x80152000, "x64 request")
            packet = c.ptr(sp + 0x20)
            check(
                packet == sp + 0x60 and c.i(sp + 0x28) == 32 and c.i(packet + 8) == 0xD3D05070,
                "x64 packet",
            )
            check(c.ptr(packet + 16) == sp + 0x40 and c.r(sp + 0x40, 16) == bytes(16), "x64 params")
            return c.i(packet + 12)
        check(where == 0xD1C92 and c.i(sp + 0x20) == c.i(obj + 0x7D8), "x64 channel")
        return c.i(sp + 0x20)
    if root:
        check(where in (0xA4E84, 0xA4EBF) and c.i(sp + 4) == 0xD3D05070, "x86 packet")
        return c.i(sp + 8)
    check(where == 0xA708E and c.i(sp + 8) == c.i(obj + 0x614), "x86 channel")
    return c.i(sp + 8)
