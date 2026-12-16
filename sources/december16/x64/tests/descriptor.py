"""Verify the early Pascal SEC2 descriptor shape with synthetic addresses only."""

import json
import subprocess
import sys
import tempfile
from itertools import product
from pathlib import Path
from struct import pack, unpack

import unicorn as uc
from fixtures import CPU
from images import check, core, digest
from providers import decode
from unicorn.x86_const import (
    UC_X86_REG_EBX,
    UC_X86_REG_EDI,
    UC_X86_REG_ESI,
    UC_X86_REG_RBP,
    UC_X86_REG_RBX,
    UC_X86_REG_RSI,
)

class Handoff(CPU):
    def __init__(self, p, moved):
        super().__init__(p, moved)
        self.node = self.mem + 0x7100
        self.dst = self.mem + 0xA000
        self.metadata = self.mem + 0xC000
        self.source = self.node + (0x110 if self.wide else 0x10C)
        self.pc = 0x37E029 if self.wide else 0x7171D4
        self.join = 0x37E03F if self.wide else 0x7171E8
        copy = self.base + (0x470E0 if self.wide else 0x460D10)
        # Only inspect the outgoing copy. Never execute the kernel primitive or firmware.
        def inspect(u, pc, n, unused):
            sp = self.rr(self.sp)
            if self.wide:
                check(sp % 16 == 8, "x64 alignment")
                dst, src, length = [self.rr(r) for r in self.regs[:3]]
            else:
                dst, src, length = unpack("<III", self.r(sp + 4, 12))
            check(dst == self.dst and length <= 0x100, "destination contract")
            self.observed.append((src == self.source, self.r(src, length)))
            self.rw(self.ax, dst)
            self.rw(self.sp, sp + (8 if self.wide else 16))
            self.rw(self.ip, self.ptr(sp))

        self.u.hook_add(uc.UC_HOOK_CODE, inspect, begin=copy, end=copy)

    def run_case(self, chip, kind, size, capacity, metadata, inputs):
        w = self.wide
        self.observed = []
        decode(self, 0x12000000, chip << 20)
        self.w(self.node, bytes(0x200))
        self.w(self.node + (8 if w else 4), pack("<I", kind))
        self.w(self.node + (0xF8 if w else 0xF4), pack("<I", capacity))
        self.w(self.node + (0x15C if w else 0x158), pack("<I", size))
        self.w(self.node + (0x178 if w else 0x168), pack(self.p.fm, self.metadata if metadata else 0))
        if metadata:
            self.w(self.metadata, metadata)
        self.w(self.source, inputs)
        for reg, val in zip(
            [UC_X86_REG_RBP, UC_X86_REG_RSI, UC_X86_REG_RBX]
            if w
            else [UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_EBX],
            [self.mem, self.node, self.dst],
        ):
            self.rw(reg, val)
        self.rw(self.sp, self.top - 8)
        before = [self.rr(r) for r in self.nonvol]
        check(self.run(self.pc, self.join) == self.base + self.join, "copy return")
        check(
            before == [self.rr(r) for r in self.nonvol] and self.rr(self.sp) == self.top - 8,
            "callee state",
        )
        check(
            self.r(self.source, len(inputs)) == inputs
            and self.rr(self.ax) == self.dst
            and len(self.observed) == 1,
            "copy effects",
        )
        return self.observed[0]
