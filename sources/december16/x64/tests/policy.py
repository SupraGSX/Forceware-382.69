"""Compare class 2 in the persisted miniport to the November serializer."""

import re
from struct import pack, unpack_from
from collections import Counter
from itertools import product
import unicorn as uc

from fixtures import CPU
from images import check

ACTIVE = 0x1046B41

# Pair XP stock serializers by method call tree and returned fields.
# RVAs only. Do not copy x86 dispatch addresses into an AMD64 object.
SERIALIZERS = {
    0: (0x807060, 0x49F340),
    1: (0x806C20, 0x49EE60),
    2: (0x807A20, 0x49FF40),
    3: (0x807840, 0x49FD10),
    4: (0x806700, 0x49E8A0),
    5: (0x8075C0, 0x49F9E0),
    7: (0x8073B0, 0x49F740),
    9: (0x806510, 0x49E620),
    10: (0x708EB0, 0x36D7D0),
    11: (0x8068F0, 0x49EAD0),
}
PREDICATES = {
    0: (0x806FF0, 0x49F2C0),
    1: (0x806BF0, 0x49EE30),
    2: (0x8079F0, 0x49FF10),
    3: (0x8077A0, 0x49FC50),
    4: (0x8066D0, 0x49E870),
    5: (0x807590, 0x49F9B0),
    7: (0x807380, 0x49F710),
    9: (0x806500, 0x49E610),
    10: (0x71D220, 0x3856F0),
    11: (0x8068C0, 0x49EAA0),
}
GET_LIMIT = (0x709350, 0x36DE20)
AUXILIARY = {4: (0x80F590, 0x4A9070), 5: (0x80F3A0, 0x4A8DC0)}
SIZE = 0xE60
SHA = "cd1d6f13b1a2fe6d4d96c38e52390048a7e99345acf52268f261a8499acffeef"


class Power(CPU):
    def __init__(self, p, moved, code):
        super().__init__(p, moved)
        self.entry = ACTIVE
        if self.wide:
            self.entry = code
        self.gpu = self.mem
        self.power = self.mem + 0x3000
        self.clock = self.mem + 0x6000
        self.array = self.mem + 0x9400
        self.objects = self.mem + 0x9800
        self.order = self.mem + 0xB800
        self.domains = self.mem + 0xC000
        self.out = self.mem + 0x10000
        self.cb = self.mem + 0x13000
        self.events = []
        self.hooks = {2: 3, 3: 0, 4: 3, 5: 3, 6: 4}
        for n, rvas in [(0, GET_LIMIT), *[(1, x) for x in PREDICATES.values()], *AUXILIARY.items()]:
            addr = self.base + rvas[self.wide]
            self.u.hook_add(uc.UC_HOOK_CODE, self.observe, n, begin=addr, end=addr)
        for n in self.hooks:
            addr = self.cb + n * 32
            self.w(addr, b"\xcc")
            self.u.hook_add(uc.UC_HOOK_CODE, self.respond, n, begin=addr, end=addr)
        if not self.wide:
            self.ptrw(self.base + 0x88B888, self.cb + 3 * 32)
        self.ptrw(self.gpu + (0x1F98 if self.wide else 0x16C8), self.power)
        self.ptrw(self.gpu + (0x1E70 if self.wide else 0x1634), self.clock)
        self.init_clock()

    def observe(self, u, pc, size, n):
        # Observe real callbacks in place, including the native type dispatch.
        sp = self.rr(self.sp)
        if self.wide:
            check(sp % 16 == 8, "callback alignment")
            gpu, power, obj, k = [self.rr(r) for r in self.regs]
        else:
            gpu, power, obj, k = [self.i(sp + 4 + i * 4) for i in range(4)]
        check(gpu == self.gpu, "wrong GPU owner")
        if n in (0, 1):
            k &= 0xFF
            check(power == self.power and obj == self.objects, "wrong policy owner")
            check(k in (0, 2, 3) if n == 0 else k == 0xFD, "unexpected selector")
            self.events.append((n, k))
        else:
            check(power == self.objects + (n - 3) * 0x300, "wrong subgroup ownership")
            self.events.append((n, 0))

    def respond(self, u, pc, size, n):
        sp = self.rr(self.sp)
        argc = self.hooks[n]
        if self.wide:
            check(sp % 16 == 8, "PMGR callback misaligned")
            args = [self.rr(r) for r in self.regs[:argc]]
        else:
            args = [self.i(sp + 4 + 4 * i) for i in range(argc)]
        rc = 0
        if n == 3:
            rc = 2  # Model only the x86 copy helper's IRQL read.
        elif n in (4, 5):
            gpu, obj, buf = args
            check(gpu == self.gpu and obj == self.objects + (n - 3) * 0x300, "auxiliary owner")
            rc = 0x65
            self.events.append((n, rc))
        elif n in (2, 6):
            check(args[0] == self.gpu, "error callback owner")
            rc = 0x3F if n == 2 else 0x65
            self.events.append((n, rc))
        self.rw(self.ax, rc)
        self.rw(self.sp, sp + (8 if self.wide else 4 * (1 + argc)))
        self.rw(self.ip, self.ptr(sp))

    def ptrw(self, a, v):
        self.w(a, pack(self.p.fm, v))

    def word(self, a, v):
        self.w(a, pack("<I", v))

    def byte(self, a, v):
        self.w(a, bytes([v]))

    def init_clock(self):
        cl = self.clock
        self.cg = g = cl + (0x27C0 if self.wide else 0x1EE0)
        self.ct = 0x18 if self.wide else 0x10
        self.vec = cl + (0x29F0 if self.wide else 0x2014)
        full = self.mem + 0x9300
        for ptr in [full, self.vec]:
            self.w(ptr - 4, b"\xa5" * 20)
            check(
                self.call(0x432BA0 if self.wide else 0x7AD2E0, ptr, 32, 0) == 0, "clock mask constructor"
            )
            check(
                self.r(ptr, 2) == b"\x20\x01" and self.i(ptr + 4) == 0xFFFFFFFF and not self.i(ptr + 8),
                "M32 header",
            )
            check(self.r(ptr - 4, 4) + self.r(ptr + 12, 4) == b"\xa5" * 8, "M32 guard")
        self.ptrw(g + (16 if self.wide else 12), full)
        self.ptrw(g + 8, self.array)
        self.ptrw(g + (0x70 if self.wide else 0x44), self.base + (0x17FAE0 if self.wide else 0x568460))
        self.full = full
        self.group = self.power + (0x1A28 if self.wide else 0x10F8)
        self.group_size = 0x218 if self.wide else 0x11C
        self.header = self.power + (0x19D0 if self.wide else 0x10A0)
        self.tool = 0x18 if self.wide else 0x10
        self.filter = 0x1CC if self.wide else 0x1B0
        self.type_method = 0x1D8 if self.wide else 0x1B8
        self.default_limit = 0x218 if self.wide else 0x1D8
        self.extra = 0x230 if self.wide else 0x1E4
        self.nested = 0x48 if self.wide else 0x2C

    def clocks(self, mask, selected, gpc=0):
        count = mask.bit_length()
        self.word(self.cg, mask)
        self.byte(self.cg + 4, int(bool(mask)))
        self.byte(self.cg + self.ct, count)
        self.byte(self.cg + self.ct + 1, count - 1 if count else 255)
        self.word(self.vec + 8, selected)
        self.word(self.full + 8, mask)
        for i in range(32):
            obj = self.domains + 0x200 * i
            slot = self.array + i * self.p.ptr
            self.ptrw(slot, obj if mask >> i & 1 else 0)
            if not (mask >> i & 1):
                continue
            self.w(obj, bytes([4, i]))
            self.word(obj + (0x40 if self.wide else 0x24), 0x10000 if gpc == i else 0x20000)
            self.word(obj + (0x138 if self.wide else 0xB8), mask & 1 if i != gpc else 0)

    def mask(self):
        if self.wide:
            return self.call(0x3D9240, self.gpu)
        self.rw(self.ax, self.gpu)
        return self.call(0x806A60)

    def configure(
        self,
        kind,
        fl=1,
        param=10,
        value=100,
        special=0,
        fail=0,
        index=0,
        excluded=False,
        aux=True,
        mask=7,
        selected=7,
    ):
        self.events = []
        self.clocks(mask, selected)
        self.w(self.objects, bytes(0x900))
        self.w(self.order, bytes(0x400))
        self.w(self.header, bytes(0x740))
        self.w(self.header, bytes([0x30, 0x02]))
        self.w(
            self.header + 4,
            pack(
                "<8I", 1 << index, 0x8888, 0x4120, 0xFF, 0, (1 << index if excluded else 0), 0x111, 0x311
            ),
        )
        self.w(self.header + 0x24, bytes([0, 1, 2, 3, index if special else 255, 255, 4]))
        self.w(self.header + 0x50, pack("<HHB", 23, 33, 17))
        obj = self.objects
        entry = SERIALIZERS.get(kind, SERIALIZERS[10])[self.wide]
        self.w(obj, bytes([kind, index]))
        self.ptrw(obj + self.tool, self.cb + 64 if fail == 2 else self.base + entry)
        self.ptrw(obj + self.type_method, self.base + PREDICATES.get(kind, PREDICATES[10])[self.wide])
        self.ptrw(obj + self.default_limit, self.base + GET_LIMIT[self.wide])
        for k, offset in enumerate((0x48, 0x90, 0xD8, 0x168, 0x120)):
            self.word(obj + offset + (0x1C if self.wide else 0), (value + 10 * k) & 0xFFFFFFFF)
        h = obj + (0x40 if self.wide else 0x24)
        self.w(h, bytes([3, 4, 5, 0]))
        self.word(h + 4, 13)
        self.w(h + 0x18, bytes([11, 12, 13, 14, 15, 16]))
        self.byte(obj + self.filter - 4, 7)
        self.word(obj + self.filter, fl)
        self.word(obj + self.filter + 4, param)
        extra = obj + self.extra
        self.w(extra, bytes((i + 29) & 255 for i in range(48)))
        self.byte(extra + 9, 1)
        if kind in (1, 2):
            self.w(extra + (16 if self.wide else 12), bytes(range(41, 50)))
        if kind == 11:
            tail = obj + (0x240 if self.wide else 0x1F0)
            self.w(tail, pack("<HHB", 81, 55, 7))
            self.word(tail + 8, 0x12345678)
            self.w(tail + 12, bytes([22, 23, 24, 25, 26]))
            self.byte(obj + (0x245 if self.wide else 0x1F5), int(bool(special)))
        if kind in (5, 7):
            child = extra + (8 if kind == 5 else 16) if self.wide else extra + (4 if kind == 5 else 12)
            self.child = child
            self.byte(child, 0xFB)
            self.byte(child + (0x40 if self.wide else 0x24), 0x1E)
            self.word(child + (0x42 if self.wide else 0x26), value)
            self.ptrw(
                child + self.nested,
                self.cb + 6 * 32 if fail == 6 else self.base + (0x4F19B0 if self.wide else 0x84A810),
            )
        for n in range(3):
            grp = self.group + n * self.group_size
            slot = index if not n else 31 if n == 1 else 15
            if n and not aux:
                continue
            a = self.order + 0x100 * n
            owner = self.objects + n * 0x300
            self.word(grp, 1 << slot)
            self.byte(grp + self.ct, slot + 1)
            self.ptrw(grp + 8, a)
            self.ptrw(a + slot * self.p.ptr, owner)
            if n:
                self.ptrw(
                    owner + self.tool,
                    self.cb + (n + 3) * 32 if fail == n + 3 else self.base + AUXILIARY[n + 3][self.wide],
                )
                self.byte(owner + 1, slot)
                h = owner + (0x40 if self.wide else 0x24)
                self.byte(h, slot)
                if n == 1:
                    self.w(owner + (0x60 if self.wide else 0x34), pack("<H", value & 65535))
                else:
                    self.w(h + 1, pack("<BH", 2, value & 65535))
                    self.w(owner + (0x50 if self.wide else 0x2C), pack("<IBB", 0x12345678, 0, 31))
        self.w(self.out - 16, b"\xa5" * 16 + bytes(SIZE) + b"\xa5" * 16)

    def execute(self):
        rc = self.call(self.entry, self.gpu, self.power, self.out)
        check(
            self.r(self.out - 16, 16) + self.r(self.out + SIZE, 16) == b"\xa5" * 32, "PMGR output bounds"
        )
        events = list(self.events)
        return rc, self.r(self.out, SIZE), self.r(self.objects + self.extra + 9, 1), events


def prove_route(p):
    def edge(rva, op):
        raw = p.raw(rva, 5)
        check(raw[0] == op, "power path opcode")
        return rva + 5 + unpack_from("<i", raw, 1)[0]

    check(
        edge(0x10461DC, 0xE8) == ACTIVE and edge(ACTIVE, 0xE9) == 0x1064E85, "active policy destination"
    )
    check(p.raw(0x10461D2, 4) == bytes.fromhex("837d1002"), "class 2 selector")
    # Check E8/E9 candidate edges to each compiled public entry, not just the first
    # byte of a block (the latter points to a local validation routine).
    roots = (0x1063715, 0x1063C8B, 0x1064230, 0x106480C, 0x1064E85)
    edges = {hex(r): [] for r in roots}
    for section, rv, n, offset, _, flags in p.sections:
        if not flags & 0x20000000:
            continue
        raw = p.b[offset : offset + n]
        for m in re.finditer(rb"[\xe8\xe9]", raw):
            i = m.start()
            if i + 5 > n:
                continue
            dest = rv + i + 5 + unpack_from("<i", raw, i + 1)[0]
            if dest in roots:
                edges[hex(dest)].append(hex(rv + i))
    check(list(edges.values()) == [[], [], [], [], [hex(ACTIVE)]], "unexpected direct PMGR edges")
    return edges


def workload_masks(x, y):
    count = 0
    for mask in [0xFF, 0x80000081, 0xFFFF, 0xFFFFFFFF]:
        selected = {0, 1, mask, mask & 0x81, mask & 0x80000000, mask & 0x80000080}
        if mask == 0xFF:
            selected.update(range(256))
        for idx, subset in product((0, mask.bit_length() - 1), sorted(selected)):
            # A non-GPC domain in this synthetic layout also depends on domain 0.
            rest = subset & ~(1 << idx)
            expected = rest | int(bool(rest))
            for c in (x, y):
                c.clocks(mask, subset, idx)
                value = c.mask()
                check(value == expected, ("native clock mask", hex(mask), idx, hex(subset), hex(value)))
            count += 1
    return count


def compare(x, y):
    n = Counter()

    def pair(status):
        a = x.execute()
        b = y.execute()
        check(a == b, "power wire data, return, transient state or callback sequence mismatch")
        check(a[0] == status, ("unexpected PMGR return", hex(a[0]), hex(status)))
        return a

    for kind, flt, value, idx, special, aux in product(
        SERIALIZERS,
        [(0, 0), (1, 1), (2, 0), (3, 255)],
        [0, 100, 0x7FFFFFFF, 0xFFFFFFE0],
        [0, 9, 31],
        [0, 1],
        [True, False],
    ):
        fl, param = flt
        for c in (x, y):
            c.configure(kind, fl, param, value, special, index=idx, aux=aux)
        _, out, after, events = pair(0)
        n["serialized"] += 1
        start = 64 + 64 * idx
        check(
            out[start] == kind and out[start + 26 : start + 28] == bytes([fl, param]), "type or filter"
        )
        check(unpack_from("<I", out, 4)[0] == 1 << idx, "policy mask")
        check(
            unpack_from("<I", out, 32)[0] == (special << idx if kind in (1, 2, 7, 11) else 0),
            "type classification",
        )
        check(events.count((1, 0xFD)) == special, "partition predicate count")
        if aux:
            check(
                out[0x850 + 31 * 32 + 2] == 31
                and unpack_from("<H", out, 0x850 + 31 * 32 + 4)[0] == value & 65535,
                "association",
            )
            check(
                out[0xC60 + 15 * 16 : 0xC60 + 16 * 16]
                == pack("<6BHI4B", 0, 0, 0, 15, 2, 0, value & 65535, 0x12345678, 0, 31, 0, 0),
                "event row",
            )
        check(
            (4, 0) in events and (5, 0) in events if aux else not any(k in (4, 5) for k, _ in events),
            "subgroup call",
        )
        if kind == 11:
            check(
                unpack_from("<I", out, start + 48)[0] == 7 and out[start + 40] == special,
                "workload mask and side byte",
            )
        if kind in (1, 2, 7, 11):
            check(after == b"\0", "one-shot domain flag not cleared")
    for kind in SERIALIZERS:
        for c in (x, y):
            c.configure(kind, excluded=True)
        result = pair(0)
        check(result[1][64:128] == bytes(64) and result[2] == b"\x01", "excluded object changed")
        n["excluded"] += 1
        for fail in (2, 4, 5, 6):
            if fail == 6 and kind not in (5, 7):
                continue
            for c in (x, y):
                c.configure(kind, fail=fail)
            pair(0x3F if fail == 2 else 0x65)
            n["callback_failures"] += 1
    for kind in [6, 8, 12, 255]:
        for c in (x, y):
            c.configure(kind)
        result = pair(0x1F)
        check(not any(result[1]) and not result[3], "unknown kind reached serialization")
        n["unsupported_types"] += 1

    def corrupt(c, t):
        obj = c.objects
        return [
            (0, c.gpu + (0x1E70 if c.wide else 0x1634), 0),
            (0, c.cg + 8, 0),
            (1, c.cg + c.ct, 33),
            (1, c.cg + c.ct, 0),
            (4, c.vec + 8, 0),
            (4, c.vec + 8, 8),
            (4, c.vec + 8, 1),
            (0, c.array, 0),
            (1, c.domains, 3),
            (1, c.domains + 1, 2),
            (4, c.domains + (0x138 if c.wide else 0xB8), 8),
            (4, c.domains + (0x40 if c.wide else 0x24), 0x20000),
            (4, c.domains + 0x200 + (0x40 if c.wide else 0x24), 0x10000),
            (1, c.group + c.ct, 0),
            (1, c.group + c.ct, 33),
            (0, c.group + 8, 0),
            (0, c.order, 0),
            (0, obj + c.tool, 0),
            (0, obj + c.type_method, 0),
            (4, obj + c.filter, 4),
            (4, obj + c.filter + 4, 256),
            (4, obj + c.filter, 0),
            (1, obj + 0x300, 3),
            (1, obj + 0x600, 4),
            (1, obj + (0x245 if c.wide else 0x1F5), 2),
            (1, obj + (0x24C if c.wide else 0x1FC), 255),
        ][t]

    def reject():
        r = pair(0x1F)
        check(not any(r[1]) and not r[3], "failed validation changed output or reached callbacks")
        n["invalid_objects"] += 1

    for trial in range(26):
        for c in (x, y):
            c.configure(11)
            width, pos, val = corrupt(c, trial)
            {0: c.ptrw, 1: c.byte, 4: c.word}[width](pos, val)
        reject()
    for kind, invalid_type in product((5, 7), (False, True)):
        for c in (x, y):
            c.configure(kind)
            if invalid_type:
                c.byte(c.child, 0)
            else:
                c.ptrw(c.child + c.nested, 0)
        reject()
    return dict(n)



def install_owner(c,tables,index,anchor):
    import providers as pr
    c.w(anchor,bytes(0x2000))
    if index:
        pr.decode(c,0x12000000,(0x130+pr.DIES[index])<<20)
        fn=c.ptr(tables[index])
        out=anchor+(0x2a0 if c.wide else 0x154)
        c.call(fn-c.base,c.mem,out)
        check(c.ptr(out+26*c.p.ptr)!=0,"missing active secure method")
    c.w(c.mem+(0x1fc8 if c.wide else 0x16e0),pack(c.p.fm,anchor if index else 0))

def producers(c):
    from unicorn.x86_const import (UC_X86_REG_R15 as r15,UC_X86_REG_R9 as r9, UC_X86_REG_RDI as rdi,
        UC_X86_REG_RDX as rdx, UC_X86_REG_RBX as rbx,UC_X86_REG_RBP as rbp,UC_X86_REG_RCX as rcx,
        UC_X86_REG_EBP as ebp,UC_X86_REG_EDI as edi,UC_X86_REG_ESI as esi,UC_X86_REG_ECX as ecx)
    import providers as pr
    tabs=pr.registration(c)
    src=c.top-0x800
    dst=c.mem+0x8000
    field=0x245 if c.wide else 0x1f5
    frame=0x130 if c.wide else 0x188
    data=c.mem+0xa000
    out=[]
    for k in (None,0x37,0x38,0x3a,0x3b,0x3c):
        install_owner(c,tabs,k,c.mem+0x10000)
        c.w(c.mem+(0x1eb8 if c.wide else 0x1658),pack(c.p.fm,data))
        for b in range(256):
            active=k in (0x3b,0x3c)
            before=b"\x5b"*16
            expected=bytearray(before)
            if active:expected[4]=b>>7
            addr=src+frame+field-4
            c.w(addr,before)
            c.rw(c.sp,src)
            c.rw(r15 if c.wide else edi,c.mem)
            c.rw(rdx if c.wide else c.ax,0x1fe600|b)
            begin,end=(0x4a2bac,0x4a2bb3) if c.wide else (0x80a072,0x80a078)
            check(c.run(begin,end)==c.base+end and c.rr(c.sp)==src,"parse flow")
            check(c.r(addr,16)==bytes(expected) and c.rr(r9 if c.wide else esi)==data,"BIOS flags")
            check(c.rr(rdx if c.wide else c.ax)==(0x1fe600|b),"BIOS register")
            c.rw(rbp if c.wide else ebp,c.mem)
            c.rw(rdi if c.wide else edi,src+frame)
            c.rw(rbx if c.wide else esi,dst)
            if c.wide:c.rw(rcx,c.mem)
            c.w(dst+field-4,b"\xab"*16)
            begin,end=(0x49edb4,0x49edbb) if c.wide else (0x806b85,0x806b8d)
            check(c.run(begin,end)==c.base+end and c.rr(c.sp)==src,"constructor flow")
            check(c.rr(rcx if c.wide else c.ax)==c.mem and (c.rr(c.ax if c.wide else ecx)&255)==0x5b,"constructor replay")
            made=c.r(dst+field-4,16)
            check(made==b"\xab"*4+bytes([b>>7 if active else 0xab])+b"\xab"*11,"policy flag bounds")
            out.append((c.r(addr,16),made))
    return out

def verify(x86,amd,moved,exports):
    prove_route(x86)
    first=producers(CPU(x86,moved))
    check(first==producers(CPU(amd,moved)),"flag producers")
    x=Power(x86,moved,None)
    y=Power(amd,moved,int(exports["gp108_power_class2"],16))
    return dict(flag_pairs=len(first),clock_masks=workload_masks(x,y),bytes_per_table=SIZE,**compare(x,y))
