"""Exercise monitor timings through the actual branch in the rebuilt XP image."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from struct import pack, unpack

import unicorn as uc
from fixtures import CPU
from images import check, core, digest, HASHES
from unicorn.x86_const import (
    UC_X86_REG_CS,
    UC_X86_REG_DS,
    UC_X86_REG_ES,
    UC_X86_REG_GDTR,
    UC_X86_REG_SS,
)

NATIVE = {
    "nativePrimary644": 0x50C410,
    "nativeTiming643": 0x50F2A0,
    "nativeParse644": 0x35B0,
    "alloc644": 0x37fd8,
    "free644": 0x37fd2,
}
SOURCES = {
    "edid-timings-convert.c": "fb08fc54ce44dd09806dc26ae031f0409de515e05eac025df1642964ee8eec11",
    "edid-timings-extend.c": "06a8f1d73d5985195e6492df0628599c10d4d56c06508be0c6f943dec4671bd8",
}


def fix(e):
    check(len(e) == 128, "block size")
    e[-1] = (-sum(e[:-1])) & 255
    return bytes(e)


def base_edid(n):
    b = bytearray(128)
    b[:8] = b"\0" + b"\xff" * 6 + b"\0"
    b[8:12] = bytes.fromhex("52 74 01 00")
    b[16:25] = bytes([1, 25, 1, 4, 0x80, 52, 29, 120, 0x0A])
    b[38:54] = b"\x01\x01" * 8
    # Synthetic 1920x1080p60 detailed timing. Remaining descriptors unused.
    b[54:72] = bytes.fromhex("02 3a 80 18 71 38 2d 40 58 2c 45 00 08 22 21 00 00 1e")
    for o in (72, 90, 108):
        b[o + 3] = 0x10
    b[126] = n
    return fix(b)


def cta(*vics):
    b = bytearray(128)
    b[:5] = bytes([2, 3, 5 + len(vics), 0, 0x40 | len(vics)])
    b[5 : 5 + len(vics)] = bytes(vics)
    return fix(b)


def displayid():
    b = bytearray(128)
    b[:8] = bytes([0x70, 0x12, 23, 3, 0, 3, 1, 20])
    # Type I timing. The 24-bit 10 kHz clock and horizontal/vertical fields are minus one.
    b[8:11] = (24150 - 1).to_bytes(3, "little")
    b[12:28] = pack("<8H", 2559, 159, 47 | 0x8000, 31, 1439, 40, 2, 4)
    b[28] = (-sum(b[1:28])) & 255
    return fix(b)


def vectors():
    out = {f"CTA-{i}": base_edid(1) + cta(i) for i in range(1, 119)}
    out["base"] = base_edid(0)
    out["two-extensions"] = base_edid(2) + cta(97) + displayid()
    out["type-I"] = base_edid(1) + displayid()
    out["duplicate"] = base_edid(1) + cta(97, 97)
    out["truncated"] = out["two-extensions"][:256]
    b = bytearray(cta(97))
    b[-1] ^= 1
    out["bad-checksum"] = base_edid(1) + b
    b[4] = 0x5F
    out["invalid-cta-length"] = base_edid(1) + fix(b)
    d = bytearray(displayid())
    d[28] ^= 1
    out["invalid-displayid-checksum"] = base_edid(1) + fix(d)
    return out


class Monitor(CPU):
    def __init__(self, p, moved, stock=False):
        super().__init__(p, moved)
        self.stock_timing=stock
        if stock:check(p.sha==HASHES["x64" if self.wide else "x86"]["nv4_mini.sys"],"incorrect timing baseline")
        if self.wide:
            self.primary = NATIVE["nativePrimary644"]
            check(p.raw(0x27d12,1)==b"\xe8","primary enumeration call")
            self.extended=0x27d17+p.num(0x27d13,"<i")
            if stock:check(self.extended==self.primary,"stock timing route")
            else:check(self.extended!=self.primary and self.extended>=0x9bb000,"extension entry")
            for site in (0xb8be,0xeed6):
                check(p.raw(site,1)==b"\xe8" and site+5+p.num(site+1,"<i")==self.primary,"alternate query changed")
            hooks = [NATIVE["alloc644"], NATIVE["free644"], 0x51AE60]
        else:
            self.primary = 0x861E30
            self.extended = 0x1065A14
            hooks = [0x4546BC, 0x4546B6, 0x86E22C]
            table = self.mem + 0x17000
            self.w(table, pack("<3Q", 0, 0x00CF9B000000FFFF, 0x00CF93000000FFFF))
            self.rw(UC_X86_REG_GDTR, (0, table, 23, 0))
            for reg, selector in [
                (UC_X86_REG_CS, 8),
                (UC_X86_REG_DS, 16),
                (UC_X86_REG_ES, 16),
                (UC_X86_REG_SS, 16),
            ]:
                self.rw(reg, selector)
        self.scratch = self.mem + 0x5000
        self.out = self.mem + 0x2000
        self.events = []

        def external(u, pc, n, _):
            sp = self.rr(self.sp)
            ret = self.ptr(sp)
            value = 0
            pop = self.p.ptr
            if self.wide:
                check(sp % 16 == 8, "Microsoft x64 call alignment")
            kind = hooks.index(pc - self.base)
            if kind == 0:
                args = (
                    [self.rr(r) & 0xFFFFFFFF for r in self.regs[:3]]
                    if self.wide
                    else list(unpack("<III", self.r(sp + 4, 12)))
                )
                check(args == [0, 0x3990, 0x494D564E], "allocation arguments")
                value = 0 if self.fail else self.scratch
                self.events.append("allocate")
                pop += 0 if self.wide else 12
            elif kind == 1:
                addr = self.rr(self.regs[0]) if self.wide else self.ptr(sp + 4)
                check(addr == self.scratch and not self.fail, "release")
                self.events.append("free")
                pop += 0 if self.wide else 4
            # Debug-only formatter. No formatted string is consumed in the returned timing rows.
            self.rw(self.ax, value)
            self.rw(self.sp, sp + pop)
            self.rw(self.ip, ret)

        for rva in hooks:
            self.u.hook_add(uc.UC_HOOK_CODE, external, begin=self.base + rva, end=self.base + rva)

    def measure(self, ed, extend, fail=False):
        check(not (extend and self.stock_timing),"extension requested from stock")
        self.events.clear()
        self.fail = fail
        self.w(self.mem, ed + bytes(2048 - len(ed)))
        self.w(self.out - 16, b"\xa5" * 16 + bytes(0x1504) + b"\xa5" * 16)
        self.w(self.scratch - 16, b"\xa5" * (0x3990 + 32))
        self.prepare(self.mem, len(ed), self.out, 0x10000)
        before = [self.rr(r) for r in self.nonvol]
        self.u.emu_start(
            self.base + (self.extended if extend else self.primary), self.end, count=1000000
        )
        check(
            self.rr(self.ip) == self.end and self.rr(self.sp) == self.top + (8 if self.wide else 20),
            "timing stack",
        )
        check(before == [self.rr(r) for r in self.nonvol], "timing nonvolatile register")
        check(self.r(self.mem, len(ed)) == ed, "EDID mutated")
        for pos, n in [(self.scratch, 0x3990), (self.out, 0x1504)]:
            check(self.r(pos - 16, 16) + self.r(pos + n, 16) == b"\xa5" * 32, "buffer guard")
        check(
            self.events == [] or self.events == (["allocate"] if fail else ["allocate", "free"]),
            "scratch ownership",
        )
        count = self.i(self.out)
        check(count <= 64, "timing row count")
        return (self.rr(self.ax) & 0xFFFFFFFF, self.r(self.out, 0x1504), tuple(self.events))


def compare(x86,x64,moved):
        prior = None
        cases=vectors()
        x=Monitor(x86,moved)
        y=Monitor(x64,moved)
        rows = {}
        sequence = []
        changed = []
        for label, ed in cases.items():
            ref = x.measure(ed, False)
            stock = y.measure(ed, False)
            check(stock == ref, ("stock primary differed", label))
            for fail in [False, True]:
                a = x.measure(ed, True, fail)
                b = y.measure(ed, True, fail)
                check(a == b, ("different extension result", label, fail))
                n0, n1 = stock[1][0], b[1][0]
                check(
                    b[0] == stock[0] and n0 <= n1 and b[1][4 : 4 + 84 * n0] == stock[1][4 : 4 + 84 * n0],
                    "changed primary",
                )
                if fail or label in [
                    "base",
                    "truncated",
                    "bad-checksum",
                    "invalid-cta-length",
                    "invalid-displayid-checksum",
                    "CTA-118",
                ]:
                    check(b[:2] == stock[:2], ("fallback differed", label))
                sequence.append((label, fail, b[0], digest(b[1]), b[2]))
                if not fail:
                    if n0 != n1:
                        changed.append(label)
                    if label in ["CTA-97", "CTA-107", "type-I", "duplicate", "two-extensions"]:
                        check(
                            n1 - n0 == (2 if label == "two-extensions" else 1),
                            ("timing not seen", label),
                        )
                    rows[label] = dict(
                        original=n0, with_extension=n1, output_hash=digest(b[1]), status=b[0]
                    )
        check((len(cases),len(changed))==(126,61),"monitor case count")
        return dict(edids=len(cases),extension_cases=2*len(cases),added=len(changed),mismatches=0,entry=hex(y.extended),output_digest=digest(repr(sequence).encode("ascii")))

from itertools import product
from struct import unpack_from
def synthetic():
    # EDID 1.4 base block. One standard timing plus the same CTA extension,
    # so the base timing calculation can be checked separately from additions.
    records = []
    for width, aspect, hz in product(
        (640, 720, 800, 1024, 1152, 1280, 1360, 1440, 1600, 1680, 1920, 2048),
        range(4),
        (60, 65, 70, 72, 75, 85, 100, 120),
    ):
        b = bytearray(base_edid(1))
        b[38:40] = bytes([width // 8 - 31, (aspect << 6) | (hz - 60)])
        records.append(fix(b) + cta(89, 90, 97))
    return records


def field_diff(ref, native):
    n = ref[1][0]
    check(
        native[0] == ref[0] and native[1][0] == n and native[2] == ref[2],
        "native return or timing count differs",
    )
    result = []
    for i in range(n):
        pos = 4 + i * 84
        a, b = (r[1][pos : pos + 84] for r in (ref, native))
        if a != b:
            fields = [j for j in range(0, 84, 4) if a[j : j + 4] != b[j : j + 4]]
            width, height, hz = unpack_from("<HHI", a)
            dc, dr = [tuple(unpack_from("<I", row, k)[0] for row in (a, b)) for k in (12, 40)]
            result.append(
                dict(
                    mode=[width, height, hz],
                    byte_offsets=fields,
                    pixel_clock_10khz_x86_x64=dc,
                    refresh_millihz_x86_x64=dr,
                )
            )
    check(ref[1][4 + 84 * n :] == native[1][4 + 84 * n :], "extraneous primary data")
    return result


def additional(x86,x64,moved):
    x,y=Monitor(x86,moved),Monitor(x64,moved)
    different=extras=0
    records=synthetic()
    for ed in records:
        a,b=x.measure(ed,False),y.measure(ed,False)
        diff=field_diff(a,b)
        different+=bool(diff)
        end=4+a[1][0]*84
        for fail in (False,True):
            c,d=x.measure(ed,True,fail),y.measure(ed,True,fail)
            for base,actual in ((a,c),(b,d)):
                check(base[0]==actual[0] and base[1][4:end]==actual[1][4:end],"native base timings")
                if fail:check(base[:2]==actual[:2],"allocation fallback")
            check(c[0]==d[0] and c[1][:4]==d[1][:4] and c[1][end:]==d[1][end:] and c[2]==d[2],"extended output")
            extras+=d[1][0]-b[1][0]
    check((len(records),different,extras)==(384,171,1152),"CTA extension coverage")
    return dict(cases=2*len(records),base_differences=different,added_rows=extras)
