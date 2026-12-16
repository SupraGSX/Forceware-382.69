"""Read pinned XP driver inputs and map their PE images for offline CPU fixtures."""

import re
import subprocess
from hashlib import sha256
from pathlib import Path
from struct import iter_unpack, pack_into, unpack_from


def digest(b):
    return sha256(b).hexdigest()


def check(ok, why):
    if not ok:
        raise ValueError(why)


# The directories below contain the full original extractions. No input is changed.
INPUTS = {
    "x86": "eaaef0650b6c6a99a2ed70d5e15aaf5221570ae596ca51784ff5e6fc7e5482f1",
    "x64": "d8634d1bc53aae11cf4c5c48b1f3a4294b89e17e7cb16ad152d1de62319a7da5",
    "target": "bb7ff231910851827143a7a090d0e4aca5715a2ce0f26294c8d1004ea40a00f9",
}
HASHES = {
    "x86": {
        "nv4_mini.sys": "361fbed9b779f1d4ad42c3b0c6e6a1157182bc8dfc57ab960022d6420c2edefe",
        "nv4_disp.dll": "817c05d8f9422bcaad124c39d25194aaed817f634d51286e4b4eb9aba8a7b94d",
    },
    "x64": {
        "nv4_mini.sys": "cdb1f92a62fe4f36d9121d27fedd741c9a2c044df79d09dccd4fa492c80ca733",
        "nv4_disp.dll": "8646e5ce0085f9f3684a73ecddfa69f0cf28b19338a6944e34190be6b371e0cb",
    },
    "target": {
        "nv4_mini.sys": "375884957ab5b4e72ae56b9feb1bc1865c30cf2ab1df80b2407cc0ded5ffc4f5",
        "nv4_disp.dll": "117268b1c9fa0456b2fe29a3ab566c00cff5b1dbf75444908f410ec3fa803da3",
    },
}


def member(root, label, name):
    p = Path(root) / label / "Display.Driver" / name
    if p.is_file():
        return p.read_bytes()
    z = p.with_name(p.name[:-1] + "_")
    return subprocess.check_output(["7z", "x", "-so", str(z)])


class PE:
    def __init__(self, b):
        self.b = b
        self.sha = digest(b)
        pe = unpack_from("<I", b, 60)[0]
        check(b[:2] == b"MZ" and b[pe : pe + 4] == b"PE\0\0", "invalid PE")
        machine, ns = unpack_from("<HH", b, pe + 4)
        op = pe + 24
        self.ptr = {0x14C: 4, 0x8664: 8}[machine]
        self.fm = "<Q" if self.ptr == 8 else "<I"
        self.base = unpack_from(self.fm, b, op + (24 if self.ptr == 8 else 28))[0]
        self.size, self.header = unpack_from("<II", b, op + 56)
        self.align = unpack_from("<II", b, op + 32)
        self.dirs = [
            unpack_from("<II", b, op + (112 if self.ptr == 8 else 96) + 8 * i) for i in range(16)
        ]
        sec = op + unpack_from("<H", b, pe + 20)[0]
        self.sections = []
        for i in range(ns):
            a = sec + i * 40
            name = b[a : a + 8].strip(b"\0").decode()
            vs, r, n, o = unpack_from("<4I", b, a + 8)
            check(o + n <= len(b) and r + n <= self.size, "section exceeds file or image")
            self.sections.append((name, r, n, o, vs, unpack_from("<I", b, a + 36)[0]))

    def rva(self, off):
        for _, r, n, o, _, _ in self.sections:
            if o <= off < o + n:
                return r + off - o
        return off if off < self.header else None

    def off(self, rva, n=1):
        if rva >= 0 and rva + n <= self.header:
            return rva
        for _, r, sz, o, _, _ in self.sections:
            if r <= rva and rva + n <= r + sz:
                return o + rva - r
        raise ValueError("not a file-backed RVA %s (%d bytes)" % (hex(rva), n))

    def raw(self, rva, n):
        a = self.off(rva, n)
        return self.b[a : a + n]

    def num(self, rva, fm="<I"):
        return unpack_from(fm, self.b, self.off(rva))[0]

    def string(self, rva):
        o = self.off(rva)
        return self.b[o : self.b.index(b"\0", o, o + 256)]

    def relocs(self):
        r, sz = self.dirs[5]
        if not sz:
            return
        a = self.off(r, sz)
        end = a + sz
        while a < end:
            page, n = unpack_from("<II", self.b, a)
            check(n >= 8 and n % 2 == 0 and a + n <= end, "invalid relocation block")
            for (v,) in iter_unpack("<H", self.b[a + 8 : a + n]):
                if v >> 12:
                    yield page + (v & 4095), v >> 12
            a += n

    def image(self, base):
        data = bytearray(self.size)
        data[: self.header] = self.b[: self.header]
        for _, r, n, o, _, _ in self.sections:
            data[r : r + n] = self.b[o : o + n]
        if base != self.base:
            for a, k in self.relocs():
                check(k == (10 if self.ptr == 8 else 3), "unexpected relocation")
                v = unpack_from(self.fm, data, a)[0] + base - self.base
                pack_into(self.fm, data, a, v % (1 << (8 * self.ptr)))
        return bytes(data)

    def refs(self, seq):
        return [
            self.rva(m.start())
            for m in re.finditer(re.escape(seq), self.b)
            if self.rva(m.start()) is not None
        ]


def core(root, label, part):
    name = {"sys": "nv4_mini.sys", "dll": "nv4_disp.dll"}[part]
    p = PE(member(root, label, name))
    check(p.sha == HASHES[label][name], "unexpected %s %s" % (label, name))
    return p


def text_section(p):
    return next((r, p.b[o : o + n]) for name, r, n, o, _, _ in p.sections if name == ".text")
