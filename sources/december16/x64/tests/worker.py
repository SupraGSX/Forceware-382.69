"""Model the contract of one VFE worker, with a deterministic mock for each OS/RM call."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from struct import pack

import unicorn as uc
from fixtures import CPU
from images import check, core
from providers import decode

DEST = 0x2000000


class Worker(CPU):
    def __init__(self, p, moved, candidate=None):
        super().__init__(p, moved)
        w = self.wide
        self.rm = self.mem + 0x3100
        self.gpu = self.mem
        self.lock = self.mem + 0x12000
        self.object = self.mem + 0x5A00
        self.vfe = self.mem + 0x6400
        self.scheduler = self.mem + 0xD800
        self.adapter = 0x7251
        self.pending = self.vfe + (0x6CD1 if w else 0x6071)
        self.queue_entry = 0x3D80F0 if w else 0x762EC0
        self.worker = candidate if w else 0x1062BB1
        self.legacy = 0x3D8050 if w else 0x762E30
        self.has_trial = bool(candidate)
        self.calls = []
        self.put(self.base + (0x93B270 if w else 0xC59954), self.rm)
        self.put(self.rm + (0x2310 if w else 0x2064), self.lock)
        self.put(self.gpu + (0x1E00 if w else 0x15FC), self.scheduler)
        self.w(self.scheduler + (0x445 if w else 0x229), b"\x01")
        hooks = {
            "lock": self.base + (0x63ED0 if w else 0x479A30),
            "unlock": self.base + (0x63B50 if w else 0x479710),
            "resolve": self.base + (0x53B60 if w else 0x46C070),
        }
        for i, (key, location) in enumerate(
            [
                ("queue", self.scheduler + (0x470 if w else 0x244)),
                ("lookup", self.rm + (0x188 if w else 0xC4)),
                ("ready", self.gpu + (0x1A8 if w else 0xD4)),
                ("fetch", self.vfe + (0x7C8 if w else 0x3E8)),
            ]
        ):
            hooks[key] = self.mem + 0x15000 + i * 16
            self.put(location, hooks[key])
        for name, addr in hooks.items():
            self.u.hook_add(uc.UC_HOOK_CODE, self.hook, name, begin=addr, end=addr)

    def put(self, addr, val):
        self.w(addr, pack(self.p.fm, val))

    def hook(self, u, pc, n, name):
        self.calls.append(name)
        sp = self.rr(self.sp)
        ret = self.ptr(sp)
        nargs = {"lock": 1, "unlock": 2, "resolve": 2, "queue": 3, "lookup": 2, "ready": 1, "fetch": 2}[
            name
        ]
        if self.wide:
            check(sp % 16 == 8, ("unaligned worker boundary", name))
            args = [self.rr(r) for r in self.regs[:nargs]]
        else:
            args = [self.i(sp + 4 * i) for i in range(1, nargs + 1)]
        if name == "queue":
            check(args[0] == self.gpu and args[2] == 0, "scheduler contract")
            self.chosen = args[1] - self.base
            result = 0
        elif name == "lock":
            check(args == [self.lock] and not self.owned, "acquire")
            result = 0x4D if self.case == "busy" else 0
            self.owned = not result
        elif name == "unlock":
            check(args == [self.lock, 0] and self.owned, "release")
            self.owned = False
            result = 0x78  # A distinct value checks that the earlier status survives.
        else:
            if self.has_trial or not self.wide:
                check(self.owned, "object touched outside semaphore")
            if name == "lookup":
                check(args == [self.rm, self.adapter], "lookup arguments")
                result = 0 if self.case == "no_gpu" else self.gpu
            elif name == "resolve":
                check(args == [self.gpu, self.object], "resolve arguments")
                result = 0 if self.case == "no_vfe" else self.vfe
            elif name == "ready":
                check(args == [self.gpu], "state argument")
                result = 0 if self.case == "inactive" else 1
            elif name == "fetch":
                check(args == [self.gpu, self.vfe], "fetch argument")
                result = 0x51 if self.case == "fetch_error" else 0
        self.rw(self.ax, result)
        self.rw(self.sp, sp + (8 if self.wide else 4 * (1 + nargs)))
        self.rw(self.ip, ret)

    def choose(self, chip):
        decode(self, 0x12000000, chip << 20)
        self.calls.clear()
        self.w(self.pending, b"\0")
        self.call(self.queue_entry, self.gpu, self.vfe, 0)
        check(self.calls == ["queue"] and self.r(self.pending, 1) == b"\1", "expected queue and pending")
        self.calls.clear()
        self.call(self.queue_entry, self.gpu, self.vfe, 0)
        check(not self.calls, "duplicate scheduling")
        check(self.chosen in (self.legacy, self.worker), "unexpected callback")
        return self.chosen == self.worker

    def simulate(self, case, mask=1):
        self.case = case
        self.calls.clear()
        self.owned = False
        self.put(self.gpu + (0x1E80 if self.wide else 0x163C), 0 if case == "no_object" else self.object)
        f = self.gpu + (0x960 if self.wide else 0x4E8)
        for i, offset in enumerate([0, 4, 6, 7, 23]):
            self.w(f + offset, bytes([(mask >> i) & 1]))
        self.w(self.pending - 1, bytes([0 if case == "disabled" else 1, 1]))
        fn = self.worker if self.has_trial or not self.wide else self.legacy
        status = self.call(fn, self.adapter, 0) & 0xFFFFFFFF
        check(not self.owned, "semaphore leak")
        return dict(events=self.calls[:], result=hex(status), pending=self.r(self.pending, 1)[0])
