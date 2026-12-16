"""CPU-only checks of public result fields for XP x64 NVAPI and its WOW64 pair."""

import json
import subprocess
import sys
import tempfile
from itertools import product
from pathlib import Path
from struct import pack

import unicorn as uc
from fixtures import CPU
from images import check, PE, member

DEST = 0x800000
IDS = (0xF951A4D1, 0x2926AAAD)
PINS = {
    "x86": ("x86", "nvapi.dll", "705e775b2302fa0771f7ac62e89c6eb44f747fc31ed9646d941f597ea3abfbb7"),
    "target": (
        "target",
        "nvapi.dll",
        "39e8457527090affc1ac9f169718718d0d354b29c7ee484f4554113bb35d1d3e",
    ),
    "wow": ("x64", "nvapi.dll", "774a186adde30ff42c725ee7122f92212d9c501433587e44a4f93b996cdeac00"),
    "native": ("x64", "nvapi64.dll", "98523ef6e9939d411d02f935aa1a336b87764dcd0f19b88737e201e5ccbf20a4"),
}


class Version(CPU):
    def __init__(self, key, p, moved):
        super().__init__(p, moved)
        # Two adjacent public table records hold the function pointer before the 32-bit selector.
        record = 0x369608 if self.wide else 0x2DB45C
        entries = []
        for j, id_num in enumerate(IDS):
            a = self.base + record + j * 2 * p.ptr
            check(self.i(a) == id_num, "NVAPI interface ID")
            entries.append(self.ptr(a - p.ptr) - self.base)
        self.display, self.system = entries
        check(self.display == (0x97520 if self.wide else 0x87BB0), "display wrapper")
        check(
            self.system == dict(native=0x1A8840, wow=0x184AC0, x86=0x184B10, target=0x184B10)[key],
            "system wrapper",
        )
        if not self.wide:
            # Model the 32-bit per-thread exception chain. Check its restoration after return.
            self.u.mem_map(0, 4096)
            self.w(0, b"\xff" * 4)
        self.out = self.mem + 0x9000
        self.handle = self.mem + 0x5100
        backend = self.mem + 0x11000
        self.w(self.base + (0x3A65C8 if self.wide else 0x310C6C), pack(p.fm, backend))
        points = (
            (0x1BA840, 0x1F0590, 0x1F1780, 0x1F0840)
            if self.wide
            else (
                (0x195D10, 0x1C6EF0, 0x1C7F60, 0x1C71E0)
                if key == "wow"
                else (0x195D50, 0x1C6F10, 0x1C7F80, 0x1C7200)
            )
        )

        def model(u, pc, n, unused):
            sp = self.rr(self.sp)
            extra = 0
            code = 0
            if self.wide:
                check(sp % 16 == 8, "x64 mock stack")
            if pc == backend:
                output = self.rr(self.regs[1]) if self.wide else self.ptr(sp + 8)
                check(output == self.out, "display result pointer")
                self.w(output + 4, pack("<I", self.number))
                self.w(output + 8, self.data)
                self.calls.append("query")
                code = self.status
            elif pc == self.base + points[0]:
                code = self.ready
                self.calls.append("ready")
            elif pc == self.base + points[1]:
                passed = self.rr(self.regs[1]) if self.wide else self.ptr(sp + 4)
                check(passed == self.input_handle, "handle argument")
                self.calls.append("open")
                extra = 0 if self.wide else 4
            elif pc == self.base + points[2]:
                self.calls.append("validate")
                code = self.valid
            else:
                self.calls.append("close")
                code = 0xFFECAADD
            self.rw(self.ax, code & 0xFFFFFFFF)
            self.rw(self.ip, self.ptr(sp))
            self.rw(self.sp, sp + p.ptr + extra)

        for a in [self.base + r for r in points] + [backend]:
            self.u.hook_add(uc.UC_HOOK_CODE, model, begin=a, end=a)
        self.u.ctl_flush_tb()

    def invoke(self, func, *args):
        self.prepare(*args)
        self.calls = []
        before = [self.rr(r) for r in self.nonvol]
        check(self.run(func) == self.end, "unexpected return")
        check(self.rr(self.sp) == self.top + self.p.ptr, "NVAPI cdecl or x64 stack")
        check(before == [self.rr(r) for r in self.nonvol], "callee-saved registers")
        if not self.wide:
            check(self.i(0) == 0xFFFFFFFF, "32-bit thread chain")
        return self.rr(self.ax) & 0xFFFFFFFF

    def branch(self, ready, present, version):
        self.ready = ready
        guard = b"\xa5" * 100
        self.w(self.out - 8, guard)
        status = self.invoke(self.system, self.out if present else 0, self.out + 16)
        expect = (-4 if not ready else (-14 if not present else 0)) & 0xFFFFFFFF
        check(status == expect and self.calls == ["ready"], "SYS status")
        want = bytearray(guard)
        if not status:
            want[8:12] = pack("<I", version)
            want[24:32] = b"r367_00\0"
        check(self.r(self.out - 8, len(guard)) == want, "version store or branch data")

    def public(self, ready, present, tag, handle, valid, status, number, custom):
        self.ready, self.input_handle, self.valid = ready, self.handle if handle else 0, valid
        self.number, self.status = number, status
        self.data = bytes((i * 17 + number) % 256 for i in range(132))
        guard = bytearray(b"\xa5" * (8 + 140 + 8))
        guard[8:12] = pack("<I", tag)
        self.w(self.out - 8, bytes(guard))
        code = self.invoke(self.display, self.input_handle, self.out if present else 0)
        expected = ["ready"]
        if not ready:
            expect = -4
        elif not present:
            expect = -5
        elif tag != 0x1008C:
            expect = -9
        else:
            expected += ["open", "validate"]
            if not valid:
                expect = -8 if handle else -6
            else:
                expected += ["query"]
                expect = status
                label = 38269 if custom and status == 0 and number == 36881 else number
                guard[12:16] = pack("<I", label)
                guard[16:148] = self.data
            expected += ["close"]
        check(
            code == expect & 0xFFFFFFFF and self.calls == expected,
            ("display status", code, expect, self.calls),
        )
        check(self.r(self.out - 8, len(guard)) == guard, "public buffer data")
        return code, bytes(guard), expected
