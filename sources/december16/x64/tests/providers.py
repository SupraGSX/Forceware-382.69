"""Compare XP registration calls, decoded identities and selected firmware. Offline only."""

import json
import sys
import zlib
from pathlib import Path
from struct import pack, unpack

import unicorn as uc
from fixtures import CPU
from images import check, core, digest

DIES = {0x37: 2, 0x38: 4, 0x3A: 6, 0x3B: 7, 0x3C: 8}


def decode(c, primary, secondary):
    src, dst, entry = (0xD10, 0xC90, 0x249D70) if c.wide else (0x770, 0x6F4, 0x4E39B0)
    c.w(c.mem + src, pack("<II", primary, secondary))
    c.w(c.mem + dst - 4, b"\xa5" * 64)
    c.call(entry, c.mem)
    fields = unpack("<16I", c.r(c.mem + dst - 4, 64))
    tag = 0xA5A5A5A5
    expected = (
        tag,
        primary >> 20 & 15,
        primary >> 20 & 0x1F0,
        primary >> 4 & 15,
        primary & 15,
        tag,
        0,
        primary >> 29,
        secondary >> 20 & 15,
        secondary >> 20 & 0x1F0,
        secondary >> 16 & 15,
        secondary >> 12 & 15,
        tag,
        secondary >> 8 & 15,
        secondary >> 29,
        tag,
    )
    check(fields == expected, ("decoded fields", hex(primary), fields, expected))
    return fields


def identity(c):
    for i in range(512):
        # Different family/implementation in the two input words, plus varying revision fields.
        a = (i << 20) | (i * 0xADD15 & 0xE00FFFFF)
        b = a ^ 0xFFFFFFFF
        decode(c, a, b)
    return 512


def registration(c, fail=None):
    """Intercept the table sink, recording its arguments instead of touching driver state."""
    start, sink = (0x454A0, 0x107DB0) if c.wide else (0x45F690, 0x501780)
    calls = {}

    def capture(u, a, n, _):
        sp = c.rr(c.sp)
        ret = c.ptr(sp)
        if c.wide:
            check(sp % 16 == 8, "x64 registration stack")
            idx, table = (c.rr(k) for k in c.regs[:2])
        else:
            idx, table = unpack("<II", c.r(sp + 4, 8))
        check(idx not in calls and c.base <= table < c.base + c.p.size, "registration record")
        calls[idx] = table
        c.rw(c.ax, 0x56 if fail == idx else 0)
        c.rw(c.sp, sp + (8 if c.wide else 12))
        c.rw(c.ip, ret)

    handle = c.u.hook_add(uc.UC_HOOK_CODE, capture, begin=c.base + sink, end=c.base + sink)
    try:
        status = c.call(start)
    finally:
        c.u.hook_del(handle)
    check(status == (0x56 if fail is not None else 0), "registration status propagation")
    return calls


def unpack_resource(c, addr):
    if not addr:
        return None
    n, data, mode = unpack("<I4xQI4x" if c.wide else "<III", c.r(addr, c.p.ptr * 3))
    check(
        0 < n <= 4 * 1024 * 1024 and mode <= 3 and c.base <= data < c.base + c.p.size,
        ("bad descriptor", hex(addr), n, hex(data), mode),
    )
    if mode & 1:
        dec = zlib.decompressobj(-15)
        value = dec.decompress(c.r(data, min(n + 4096, c.base + c.p.size - data)), n + 1)
        check(dec.eof, "unclosed stream")
    else:
        value = c.r(data, n)
    check(len(value) == n, "resource length")
    return dict(sha256=digest(value), size=n, rva=hex(data - c.base), flags=mode)


# x86 byte offsets label positions in these particular arrays of function pointers.
# Each mapping is independently exercised in the native image where present.
OBJECTS = {
    "secure": 0,
    "pmu": 0xC,
    "acr": 0x1C,
    "dpu": 0x28,
    "fecs": 0x48,
    "gpccs": 0x64,
    "gr": 0x74,
    "generic_sec2": 0xBC,
    "signed_pmu": 0xE4,
    "signed_sec2": 0x104,
}


def initialize(c, table, off, die):
    c.w(c.mem, bytes(0x8000))
    decode(c, 0x13000000 | (die << 20), 0x13000000 | (die << 20))
    out = c.mem + 0x9000
    c.w(out, b"\xa7" * 0x2000)
    func = c.ptr(table + off * c.p.ptr // 4)
    c.call(func - c.base, c.mem, out)
    return func, out


def observe(c, idx, table, slots):
    result = {}
    for obj, offsets in slots.items():
        fn, out = initialize(c, table, OBJECTS[obj], DIES[idx])
        for off in sorted(offsets):
            getter = c.ptr(out + off * c.p.ptr // 4)
            addr = c.call(getter - c.base, c.mem)
            res = unpack_resource(c, addr)
            result[f"{obj}[{off // 4}]"] = dict(
                ctor=hex(fn - c.base),
                slot=hex(off * c.p.ptr // 4),
                getter=hex(getter - c.base),
                resource=res,
            )
    return result


def slots(late):
    # Two early DPU slots point to a generic failure routine. Only call them for
    # the two later dies whose XP constructors supply actual descriptor getters.
    return {
        "secure": range(0x68, 0x91, 8),
        "pmu": range(0x40, 0x65, 4),
        "acr": range(0x58, 0x8D, 4),
        "dpu": [0x784, 0x788, 0x78C] if late else [0x78C],
        "fecs": [0x20, 0x24, 0x28, 0x2C, 0x34, 0x38],
        "gpccs": range(0x1C, 0x35, 4),
        "gr": range(0x3DC, 0x3E9, 4),
        "generic_sec2": range(0x24, 0x2D, 4),
        "signed_pmu": range(0xC8, 0xD9, 4),
        "signed_sec2": [*range(0x58, 0x71, 4), *range(0x8C, 0xA9, 4)],
    }


def payloads(rows):
    return {key: None if not d["resource"] else (d["resource"]["size"],d["resource"]["sha256"]) for key,d in rows.items()}
