"""Offline XPDM decision tests on a CPU emulator. Never write or run a driver on the host."""

import json
import sys
from pathlib import Path
from struct import iter_unpack, pack, unpack

import unicorn as uc
from images import check, core, digest
from unicorn.x86_const import (
    UC_X86_REG_EAX,
    UC_X86_REG_EBP,
    UC_X86_REG_EBX,
    UC_X86_REG_EDI,
    UC_X86_REG_EIP,
    UC_X86_REG_ESI,
    UC_X86_REG_ESP,
    UC_X86_REG_R8,
    UC_X86_REG_R9,
    UC_X86_REG_R12,
    UC_X86_REG_R13,
    UC_X86_REG_R14,
    UC_X86_REG_R15,
    UC_X86_REG_RAX,
    UC_X86_REG_RBP,
    UC_X86_REG_RBX,
    UC_X86_REG_RCX,
    UC_X86_REG_RDI,
    UC_X86_REG_RDX,
    UC_X86_REG_RIP,
    UC_X86_REG_RSI,
    UC_X86_REG_RSP,
)


class CPU:
    """The only executable address space is Unicorn. Data and stack are synthetic."""

    def __init__(self, p, relocated):
        self.p = p
        self.wide = p.ptr == 8
        other = (0x380000000 if p.base == 0x180000000 else 0x180000000) if self.wide else 0x12000000
        self.base = other if relocated else p.base
        self.mem = 0x241000000 if self.wide else 0x41000000
        self.top = self.mem + 0x1EFF8
        self.end = self.mem + 0x1F800
        self.sp = UC_X86_REG_RSP if self.wide else UC_X86_REG_ESP
        self.ip = UC_X86_REG_RIP if self.wide else UC_X86_REG_EIP
        self.ax = UC_X86_REG_RAX if self.wide else UC_X86_REG_EAX
        self.regs = [UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9]
        self.u = uc.Uc(uc.UC_ARCH_X86, uc.UC_MODE_64 if self.wide else uc.UC_MODE_32)
        self.u.mem_map(self.base, (p.size + 4095) & ~4095)
        self.u.mem_write(self.base, p.image(self.base))
        self.u.mem_map(self.mem, 0x20000)
        self.w = self.u.mem_write
        self.rr = self.u.reg_read
        self.rw = self.u.reg_write
        self.r = lambda a, n: bytes(self.u.mem_read(a, n))
        self.i = lambda a: unpack("<I", self.r(a, 4))[0]
        self.ptr = lambda a: unpack(p.fm, self.r(a, p.ptr))[0]
        self.stops = set()
        self.nonvol = (
            [
                UC_X86_REG_RBX,
                UC_X86_REG_RBP,
                UC_X86_REG_RSI,
                UC_X86_REG_RDI,
                UC_X86_REG_R12,
                UC_X86_REG_R13,
                UC_X86_REG_R14,
                UC_X86_REG_R15,
            ]
            if self.wide
            else [UC_X86_REG_EBX, UC_X86_REG_EBP, UC_X86_REG_ESI, UC_X86_REG_EDI]
        )
        for i, r in enumerate(self.nonvol):
            self.rw(r, self.mem + 0x18000 + i * 64)

    def prepare(self, *args):
        self.rw(self.sp, self.top)
        if self.wide:
            for reg, val in zip(self.regs, args):
                self.rw(reg, val)
            self.w(
                self.top, pack("<Q", self.end) + b"\x55" * 32 + b"".join(pack("<Q", v) for v in args[4:])
            )
        else:
            self.w(self.top, pack("<I", self.end) + b"".join(pack("<I", v) for v in args))

    def run(self, rva, stop=None):
        self.u.emu_start(self.base + rva, self.end if stop is None else self.base + stop, count=50000)
        return self.rr(self.ip)

    def call(self, rva, *args):
        self.prepare(*args)
        before = [self.rr(r) for r in self.nonvol]
        check(self.run(rva) == self.end, "unexpected exit at " + hex(self.rr(self.ip) - self.base))
        check(
            self.rr(self.sp) == self.top + (8 if self.wide else 4 + 4 * len(args)),
            "return stack changed",
        )
        check(before == [self.rr(r) for r in self.nonvol], "nonvolatile register changed")
        return self.rr(self.ax)

    def stop_at(self, addresses):
        def halt(u, a, n, user):
            u.emu_stop()

        for a in addresses:
            self.u.hook_add(uc.UC_HOOK_CODE, halt, begin=self.base + a, end=self.base + a)
            self.stops.add(a)


def chip_lookup(c):
    """Artificial registration slots exercise the real lookup, not PnP or hardware init."""
    off, stride, func = (0x1E24, 16, 0x4C0E0) if c.wide else (0x1CB4, 12, 0x465650)
    table = 0x535CD0 if c.wide else 0x88FCC0
    ids = list(iter_unpack("<III", c.p.raw(table, 79 * 12)))
    obj = c.mem
    out = c.mem + 0x5000
    # High half only for the non-null 64-bit family pointer. It is tested, never dereferenced.
    nonzero = 0x300000000 if c.wide else 0x10000000
    elig = [i for i, (f, d, other) in enumerate(ids) if f and not other and 0 <= d < 16 and f < 32]
    tests = []
    for index in elig:
        f, d, _ = ids[index]
        for present in (False, True):
            a = obj + off + index * stride
            c.w(a, pack("<I", index) + pack(c.p.fm, nonzero if present else 0))
            val = (f << 24) | (d << 20)
            for trial in [val, val | 0xE00A55AA, 0, val ^ (1 << 20)]:
                c.w(out - 4, b"\xa5" * 12)
                rc = c.call(func, obj, 0, trial, out)
                actual = (rc, c.i(out))
                expect = (0, index) if (present and (trial & 0x1FF00000) == val) else (0x56, 0x4F)
                check(actual == expect, ("lookup mismatch", index, present, hex(trial), actual, expect))
                check(c.r(out - 4, 4) + c.r(out + 4, 4) == b"\xa5" * 8, "lookup overrun")
                tests.append((index, present, trial, actual))
            c.w(a, b"\0" * stride)
    return tests


def class_getters(c):
    """Run three stock registration stubs up to common registration, then their table initializers."""
    check(c.wide, "64-bit only")
    result = []
    for entry, index, table, ctor, getter, count, where in [
        (0xDBD40, 0x37, 0x837F50, 0xCB0A0, 0x245ED0, 68, 0x913EA0),
        (0xDBD60, 0x38, 0x8381E0, 0xCB170, 0x245ED0, 68, 0x913EA0),
        (0xDBD80, 0x3A, 0x838470, 0xCB180, 0x245EE0, 67, 0x9140C0),
    ]:
        c.prepare()
        check(c.run(entry, 0x107DB0) == c.base + 0x107DB0, "registration stub")
        check(
            c.rr(UC_X86_REG_RCX) == index and c.rr(UC_X86_REG_RDX) == c.base + table,
            "registration arguments",
        )
        init = c.ptr(c.base + table + 0xD8)
        check(init == c.base + ctor, "wrong native table initializer")
        output = c.mem + 0x9000
        c.w(output - 16, b"\xa5" * 0x2E0)
        c.call(ctor, c.mem + 0x6000, output)  # zeroed GPU, optional override flag clear
        check(c.r(output - 16, 16) + c.r(output + 0x2C0, 16) == b"\xa5" * 32, "constructor overrun")
        fn = c.ptr(output + 0x268)
        check(fn == c.base + getter, "wrong provider")
        out = c.mem + 0x8000
        c.w(out, b"\xa5" * 8)
        rows = c.call(fn - c.base, out)
        check(
            c.i(out) == count and rows == c.base + where and c.i(out + 4) == 0xA5A5A5A5, "class getter"
        )
        b = c.r(rows, 8 * count)
        cls = {a for a, _ in iter_unpack("<II", b)}
        wanted = {0x9870, 0x927C, 0xC197, 0xC1C0, 0xC06F}
        check(wanted.issubset(cls), "missing class")
        result.append(
            dict(
                index=hex(index),
                stub_rva=hex(entry),
                table_rva=hex(table),
                initializer_rva=hex(ctor),
                getter_rva=hex(getter),
                classes_rva=hex(where),
                pairs=count,
                sha256=digest(b),
                checked_classes=sorted(hex(i) for i in wanted),
            )
        )
    return result


def name_query(c, dev, sub, long_name):
    out = c.mem + 0x9000
    c.w(out - 16, b"\xa5" * 128)
    args = [dev, sub, out, 64, out + 72]
    if long_name:
        args.append(out + 80)
    func = (0x15ACA0 if long_name else 0x15AC10) if c.wide else (0x547AF0 if long_name else 0x547A80)
    rc = c.call(func, *args)
    check(c.r(out - 16, 16) + c.r(out + 64, 8) == b"\xa5" * 24, "name overrun")
    if rc:
        check(rc == 0x56 and c.r(out, 64) == b"\xa5" * 64, "unexpected name status")
        return rc, None, None
    bs = c.r(out, 64).split(b"\0", 1)[0]
    check(len(bs) < 64 and len(bs) == c.i(out + 72), "name length")
    return rc, bs.decode("ascii"), c.i(out + 80) if long_name else None


def records(p, label):
    a = 0x854070 if p.ptr == 8 else p.num(0x547A4A) - p.base
    n = 640 if p.ptr == 8 else p.num(0x547A54) // 12
    check(n == (650 if label == "target" else 640), "name table bound")
    return [unpack("<HH", p.raw(a + i * 3 * p.ptr, 4)) for i in range(n)]
