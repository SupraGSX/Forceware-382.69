"""Exercise 11-9 scaling preference, link history and depth in an emulator only."""

from collections import Counter
from itertools import product
from struct import pack, pack_into, unpack_from
import re

from fixtures import CPU
from images import check, core, digest
from edid import Monitor, base_edid, fix
from unicorn.x86_const import UC_X86_REG_R8, UC_X86_REG_R14, UC_X86_REG_R15

NATIVE=0x50d9b0
MODES = {
    "1440p60": (2560, 1440, 160, 41, 24150, 60),
    "wide60": (3440, 1440, 160, 40, 31975, 60),
    "wide100": (3440, 1440, 160, 70, 54350, 100),
    "4K60": (3840, 2160, 560, 90, 59400, 60),
}


def edid(mode):
    w, h, hb, vb, clock, hz = (1440, 900, 160, 30, 14880, 100) if mode == "low100" else MODES[mode]
    b = bytearray(base_edid(1))
    b[54:66] = pack(
        "<H10B",
        clock,
        w & 255,
        hb & 255,
        (w >> 8) * 16 + (hb >> 8),
        h & 255,
        vb & 255,
        (h >> 8) * 16 + (vb >> 8),
        48,
        32,
        0x35,
        0,
    )
    tags = bytes([0x67, 3, 12, 0, 0, 0, 0, 68, 0x66, 0xD8, 0x5D, 0xC4, 1, 120, 0x80])
    ext = bytearray(128)
    ext[:4] = bytes([2, 3, 4 + len(tags), 0])
    ext[4 : 4 + len(tags)] = tags
    return fix(b) + fix(ext)


def display_record(mode, table, proto=8, history=0x40, rate=20, lanes=4, limit=59400):
    w, h, *_ = MODES[mode]
    e = edid(mode)
    d = bytearray(0x3000)
    for off, val in (
        (0, 0x100),
        (8, (h << 16) | w),
        (0x18, limit),
        (0x2C, len(e)),
        (0x2CE0, 32),
        (0x2CF8, 2),
        (0x2CFC, proto),
        (0x2D00, history),
        (0x2D30, rate),
        (0x2D34, lanes),
    ):
        pack_into("<I", d, off, val)
    d[0x30 : 0x30 + len(e)] = e
    d[0x2C81:0x2C84] = bytes([3, 12, 0])
    d[0x2C3C] = 3
    d[0x234 : 0x234 + len(table)] = table
    return d


class Device(CPU):
    def __init__(self, p, moved, blob=None):
        super().__init__(p, moved)
        if self.wide:
            self.names=blob
        else:
            self.names = dict(
                dp_output_selector=0xD59F33,
                native_original=0x863140,
                native_cap=0xD599CE,
                native_hdmi=0x43B8D0,
                best_pair=0xCF73D4,
                query_pair=0xD58FB9,
                depth_fits=0xCF745A,
                choose_depth=0xCF7500,
                select_pair=0xCF7556,
            )

    def choose(
        self,
        d,
        mode,
        kind="dp_output_selector",
        closest=0,
        width=1280,
        height=720,
        hz=None,
        ceiling=0,
        missing=-1,
        flags=0x1000,
    ):
        if hz is None:
            hz = MODES[mode][-1]
        table = self.mem + 0x234
        src = self.mem + 0x4000
        out = self.mem + 0x5000
        src_bytes = pack("<6H", 0, 0, width, height, 0, hz) + bytes(52)
        desc = bytes(d)
        self.w(self.mem, desc)
        self.w(src, src_bytes)
        self.w(out - 16, b"\xa5" * 72)
        self.w(out + 32, pack("<I", flags))
        args = [src, table, closest, out, out + 32, out + 36]
        if ceiling:
            args.append(ceiling)
        if missing >= 0:
            args[missing] = 0
        rc = self.call(self.names[kind], *args)
        check(
            self.r(self.mem, len(desc)) == desc and self.r(src, len(src_bytes)) == src_bytes,
            "source modified",
        )
        check(self.r(out - 16, 16) + self.r(out + 40, 16) == b"\xa5" * 32, "scaling output overrun")
        return rc, self.r(out, 40)


def callmap(p, targets):
    calls = {dest: [] for dest in targets}
    for name, rva, rawsize, offset, _, flags in p.sections:
        if not flags & 0x20000000:
            continue
        data = p.b[offset : offset + rawsize]
        for item in re.finditer(rb"\xe8", data):
            pos = item.start()
            if pos + 5 > len(data):
                continue
            dest = rva + pos + 5 + unpack_from("<i", data, pos + 1)[0]
            if dest in calls:
                calls[dest].append(rva + pos)
    return calls


def frame_trials(c, d, mode, closest):
    """Actually execute each x64 call setup. Run the actual call into the new selector and return."""
    for start, site, reg, src, out, fl, ty in [
        (0x2E194, 0x2E1C2, UC_X86_REG_R14, 0x88, 0x100, 0x50, 0x80),
        (0x994EF1, 0x994F27, UC_X86_REG_R15, 0x60, 0xA0, 0x90, 0x168),
    ]:
        for fn in ("dp_output_selector",):
            expected = c.choose(d, mode, fn, closest=closest)
            stack = c.top - 0x800 + 8
            c.w(stack, b"\xa5" * 0x180)
            c.w(stack + src, pack("<6H", 0, 0, 1280, 720, 0, MODES[mode][-1]))
            c.w(stack + fl, pack("<I", 0x1000))
            c.w(stack + 0x158, pack("<I", closest))
            c.rw(c.sp, stack)
            c.rw(reg, c.mem)
            c.rw(UC_X86_REG_R8, closest if site == 0x2E1C2 else closest ^ 1)
            c.u.emu_start(c.base + start, c.end, count=8 if site == 0x2E1C2 else 9)
            check(c.rr(c.ip) == c.base+c.names[fn], "caller failed to reach scaling selector")
            before = [c.rr(r) for r in c.nonvol]
            check(
                [c.rr(r) for r in c.regs] == [stack + src, c.mem + 0x234, closest, stack + out],
                "caller registers",
            )
            check(c.rr(c.sp) == stack - 8 and c.ptr(stack - 8) == c.base + site + 5, "return address")
            check(
                c.ptr(stack + 32) == stack + fl and c.ptr(stack + 40) == stack + ty,
                "caller output pointers",
            )
            check(
                c.run(c.names[fn], site + 5) == c.base + site + 5 and c.rr(c.sp) == stack, "caller stack"
            )
            check([c.rr(r) for r in c.nonvol] == before, "caller nonvolatile registers")
            actual = c.rr(c.ax), c.r(stack + out, 32) + c.r(stack + fl, 4) + c.r(stack + ty, 4)
            check(
                expected == actual and c.r(c.mem, len(d)) == bytes(d),
                "caller output or display record changed",
            )
            yield hex(site)


def hdmi_classifiers(v, u):
    count = 0
    for oui, version, k, a, b in product(
        [b"\x03\x0c\0", b"\x03\x0d\0", b"\x03\x0c\x01"], (1, 2, 3), (0, 1, 2, 3), (0, 1), (0, 1, 2, 3)
    ):
        d = bytearray(0x3000)
        d[0x2C81:0x2C84] = oui
        d[0x2C3C] = version
        pack_into("<II", d, 0x2D44, a, b)
        pack_into("<I", d, 0x2DB0, k)
        results = []
        for c in (v, u):
            c.w(c.mem, bytes(d))
            results.append(c.call(c.names["native_hdmi"], c.mem))
            check(c.r(c.mem, len(d)) == bytes(d), "HDMI classifier mutation")
        check(results[0] == results[1], ("HDMI classifier disagreement", oui, version, k, a, b, results))
        count += 1
    return count


def cdecl(c, fn, *args):
    if c.wide:
        return c.call(fn, *args)
    c.prepare(*args)
    before = [c.rr(r) for r in c.nonvol]
    check(c.run(fn) == c.end and c.rr(c.sp) == c.top + 4, "x86 cdecl result")
    check([c.rr(r) for r in c.nonvol] == before, "x86 nonvolatile registers")
    return c.rr(c.ax)


PAIRS = [(6, 1), (10, 1), (6, 2), (10, 2), (6, 4), (10, 4), (20, 4), (30, 4)]


def pairs(v, u):
    result = Counter()
    for passed, rate, lanes in product(range(256), (6, 10, 20, 30), (1, 2, 4)):
        choices = [
            (r * n, (r << 8) | n)
            for i, (r, n) in enumerate(PAIRS)
            if passed >> i & 1 and r <= rate and n <= lanes
        ]
        expected = max(choices, default=(0, 0))[1]
        for c in (v, u):
            check(cdecl(c, c.names["best_pair"], passed, rate, lanes) == expected, "best trained pair")
            for active in (0, 1):
                query = expected if passed or active else (rate << 8) | lanes
                check(
                    cdecl(c, c.names["query_pair"], passed, rate, lanes, active) == query, "link history"
                )
        result["best_pair"] += 1
        result["query_pair"] += 2
    for rate, lanes, active in product((0, 12, 31, 0xFFFFFFFF), (0, 1, 3, 4, 5), (0, 1)):
        for c in (v, u):
            check(
                cdecl(c, c.names["query_pair"], 0, rate, lanes, active) == 0,
                "invalid empty-history fallback",
            )
        result["invalid_caps"] += 1
    return dict(result)


def fits(clock, rate, lanes, depth):
    if not clock or depth > 5 or rate not in (6, 10, 20, 30) or lanes not in (1, 2, 4):
        return False
    bpc = (8, 6, 8, 10, 12, 16)[depth]
    return (clock + clock // 200) * 3 * bpc <= rate * lanes * 21600


def depth(v, u, display):
    # Compare real release code in both the display DLL and miniport to the AMD64 trial.
    count = Counter()
    for rate, lanes in product((6, 10, 20, 30, 0, 31), (1, 2, 4, 3)):
        clocks = {0, 1, 14850, 16500, 24150, 31975, 54350, 59400, 108000, 0xFFFFFFFF}
        for bpc in (6, 8, 10, 12, 16):
            cap = rate * lanes * 21600 // (3 * bpc)
            n = cap * 200 // 201
            clocks.update([max(0, n - 1), n, n + 1, n + 2, cap])
        for clk, bits in product(sorted(clocks), range(7)):
            fit = fits(clk, rate, lanes, bits)
            expected = (bits or 2) if fit else 2 if 3 <= bits <= 5 and fits(clk, rate, lanes, 2) else 0
            for c in (v, u, display):
                args = (clk, rate, lanes, bits)
                check(cdecl(c, c.names["depth_fits"], *args) == int(fit), "DP capacity")
                check(cdecl(c, c.names["choose_depth"], *args) == expected, ("DP depth", args))
                out = c.mem + 0x7000
                c.w(out - 4, b"\xa5" * 16)
                result = c.call(c.names["select_pair"], 0, clk, rate, lanes, bits, 0, out, out + 4)
                want = pack("<II", rate, lanes) if fit else bytes(8)
                check(
                    result == int(fit) and c.r(out - 4, 16) == b"\xa5" * 4 + want + b"\xa5" * 4,
                    "pair output",
                )
            count["cases"] += 1
            if 3 <= bits <= 5 and expected == 2:
                count["reduced_to_8bpc"] += 1
            if not expected:
                count["no_fit"] += 1
    return dict(count)


def selections(v, u, rows):
    frames = Counter()
    results = Counter()
    examples = {}
    for mode, (w, h, hb, vb, clock, hz) in MODES.items():
        high = rows[mode]
        low = rows["low100" if hz == 100 else "low60"]
        for proto, reverse in product((1, 2, 5, 8, 9), (0, 1)):
            table = pack("<I", 2) + (high + low if reverse else low + high)
            good = display_record(mode, table, proto)
            dp = proto in (8, 9)
            label = "DP" if dp else "HDMI"

            def exercise(tag, record, want=None, **args):
                baseline = v.choose(record, mode, "native_original", **args)
                check(
                    baseline == u.choose(record, mode, "native_original", **args),
                    ("stock mismatch", mode, tag, proto),
                )
                output = v.choose(record, mode, **args)
                trial = u.choose(record, mode, **args)
                check(output == trial, ("scaling mismatch", mode, tag, proto, output, trial))
                if want is False:
                    check(trial == baseline, ("expected stock fallback", mode, tag, proto))
                if want is True:
                    check(
                        trial != baseline and trial[0] == 2 and trial[1][:32] == high[44:76],
                        ("preference missed", mode, tag, proto),
                    )
                results[label + "_cases"] += 1
                results["changed" if trial != baseline else "unchanged"] += 1
                return baseline, trial

            baseline, trial = exercise("preferred", good, True)
            check(baseline[1][:32] == low[44:76], "stock fall-back row")
            if not reverse and proto in (1, 8):
                examples[label + "-" + mode] = dict(
                    stock_khz=unpack_from("<I", baseline[1])[0] * 10, preferred_khz=clock * 10
                )
                for closest in (0, 1):
                    frames.update(frame_trials(u, good, mode, closest))
            for cap in sorted({16500, 16501, clock - 1, clock, clock + 1, 34000, 59400, 108000}):
                a = v.choose(good, mode, "native_cap", ceiling=cap)
                b = u.choose(good, mode, "native_cap", ceiling=cap)
                check(a == b, ("parameterized selector", mode, cap))
                if cap == 16500:
                    check(a == baseline, "165 MHz control")
                results["cap_comparisons"] += 1
            for limit in (0, 16500, clock - 1, clock, 59401, 108000, 108001):
                d = bytearray(good)
                pack_into("<I", d, 0x18, limit)
                exercise("limit", d, clock <= limit <= (108000 if dp else 59400))
            for idx in (0, 1, 3, 4, 5):
                exercise("optional pointer", good, idx in (4, 5), missing=idx)
            for opts in (dict(closest=1), dict(width=w + 8), dict(height=h + 1), dict(hz=hz + 1)):
                exercise("source", good, False, **opts)
            for off, value in [
                (0, 0),
                (0, 0x101),
                (0, 0x80),
                (0, 0x300),
                (8, 0),
                (0x2CF8, 0),
                (0x2CFC, 7),
                (0x2C, 0),
                (0x2C, 127),
                (0x2C, 513),
                (0x234, 0),
                (0x234, 65),
            ]:
                d = bytearray(good)
                pack_into("<I", d, off, value)
                exercise("bad record", d, False)
            for pos, mask, rechecksum in [
                (0, 2, True),
                (20, 128, True),
                (127, 1, False),
                (54, 1, True),
                (62, 1, True),
                (64, 1, True),
                (69, 1, True),
                (71, 2, True),
                (71, 128, True),
            ]:
                d = bytearray(good)
                d[0x30 + pos] ^= mask
                if rechecksum:
                    d[0x30:0xB0] = fix(d[0x30:0xB0])
                exercise("stale or invalid DTD", d, False)
            if dp:
                for history, rate, lanes, allow in [
                    (0, 20, 4, False),
                    (1, 30, 4, False),
                    (0x40, 10, 4, False),
                    (0x40, 20, 2, False),
                    (0x40, 12, 4, False),
                    (0xFF, 10, 4, clock < 35000),
                    (0x80, 30, 4, True),
                    (0x80, 20, 4, False),
                    (0x60, 10, 4, clock < 35000),
                ]:
                    d = display_record(mode, table, proto, history, rate, lanes)
                    exercise("training history", d, allow)
                d = bytearray(good)
                pack_into("<I", d, 0x2C, 128)
                exercise("base only", d, True)
            else:
                for pos, value in ((0x2C81, 0), (0x2C3C, 1), (0x2CE0, 0), (0x2C, 128)):
                    d = bytearray(good)
                    if pos == 0x2C:
                        pack_into("<I", d, pos, value)
                    else:
                        d[pos] = value
                    exercise("invalid HDMI", d, False)
                for pos, value, allow in (
                    (5, 1, False),
                    (2, 127, True),
                    (2, 3, False),
                    (18, 0, clock <= 34000),
                    (17, 33, False),
                    (17, 68, clock <= 34000),
                ):
                    d = bytearray(good)
                    d[0xB0 + pos] = value
                    d[0xB0:0x130] = fix(d[0xB0:0x130])
                    exercise("CTA capability", d, allow)
    check(results["changed"] and results["unchanged"], "no preference or control")
    return dict(cases=dict(results), executed_frames=dict(frames), examples=examples)


def verify(root,t,y,moved,meta):
    display=core(root,"target","dll")
    check(display.raw(0x3467ff,0x1cd)==t.raw(0xcf73d4,0x1cd),"DP policy")
    blob={k:int(s,16) for k,s in meta["c"]["scaling"]["exports"].items()}
    blob.update(native_cap=int(meta["sections"]["scale.native_cap"]["rva"],16),native_original=NATIVE,native_hdmi=0x1c000)
    entry=blob["dp_output_selector"]
    record=callmap(y,[NATIVE,entry])
    check(record[entry]==[0x2e1c2,0x994f27] and [v for v in record[NATIVE] if v<0x9bb000]==[0x2bbfc,0x2bce4,0x2dcbe],"scaling callers")
    v,u=Device(t,moved),Device(y,moved,blob)
    disp=CPU(display,moved)
    disp.names=dict(depth_fits=0x346885,choose_depth=0x34692b,select_pair=0x346981)
    mx,my=Monitor(t,moved),Monitor(y,moved)
    rows={}
    for mode in [*MODES,"low60","low100"]:
        data=base_edid(0) if mode=="low60" else edid(mode)
        a,b=[m.measure(data,False)[1] for m in (mx,my)]
        check(a==b and unpack_from("<I",a)[0]==1,"mode row")
        rows[mode]=a[4:88]
    return dict(classifiers=hdmi_classifiers(v,u),training=pairs(v,u),depth=depth(v,u,disp),preferences=selections(v,u,rows))
