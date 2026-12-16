"""Read-only AMD64 exception table and relocation checks on the nine native code candidates."""

from bisect import bisect_right
from collections import Counter
from pathlib import Path
from struct import iter_unpack, unpack_from

from images import PE, check, member

SITES = {
    "nv4_mini.sys": {
        "identity": 0x4C0E0,
        "register": 0x454A0,
        "registration_sink": 0x107DB0,
        "gpu_owner": 0x249D70,
        "descriptor_call": 0x37E03A,
        "worker_selector": 0x3D8112,
        "worker_callback": 0x3D8050,
        "related_worker": 0x1BAB40,
        "vpr": 0x329480,
        "power_serializer": 0x36D7D0,
        "clock_group": 0x3D9240,
        "timing_primary": 0x50C410,
        "timing_parser": 0x35B0,
        "timing_row": 0x50F2A0,
        "timing_select": 0x50D9B0,
        "timing_caller_a": 0x2E1C2,
        "timing_caller_b": 0x994F27,
    },
    "nv4_disp.dll": {"class_bit": 0xE5664, "root": 0xCF020, "channel": 0xD1BB0},
    "nvapi64.dll": {
        "display": 0x97520,
        "system": 0x1A8840,
        "report_value": 0x1A8940,
        "interface_c16c7e2c": 0xD2090,
        "interface_465f9bcf": 0x146AA0,
    },
    "nvoglnt.dll": {"create": 0xED408C, "release": 0xED4285},
    "nvcuda64.dll": {"configure": 0x9530C0},
    "nvopencl64.dll": {"configure": 0x97E640},
}


def inspect(p, name):
    # All reads below come from stock files pinned by the package routes.
    check(p.ptr == 8, "AMD64 input required")
    directory = p.raw(*p.dirs[3])
    funcs = list(iter_unpack("<III", directory))
    rows = set(funcs)
    beginnings = [x[0] for x in funcs]
    check(len(funcs) == len(rows) and funcs, "duplicate or empty runtime table")
    code = [(r, r + n) for _, r, n, _, _, f in p.sections if f & 0x20000000]

    def executable(a, b):
        return any(s <= a < b <= e for s, e in code)

    def read(rva, fmt):
        return unpack_from(fmt, p.b, p.off(rva))

    flags = Counter()
    depth = Counter()
    handlers = Counter()
    chain = {}
    lengths = {}
    prev = 0
    for row in funcs:
        a, b, u = row
        check(prev <= a and executable(a, b), f"{name} unsorted or invalid range {a:X}")
        prev = b
        check(u % 4 == 0, "unaligned unwind record")
        kind, prologue, slots, frame = read(u, "<4B")
        flag = kind >> 3
        check(kind & 7 == 1 and flag in (0, 1, 2, 3, 4), "unsupported unwind header")
        check(prologue <= b - a, "prologue exceeds code range")
        flags[flag] += 1
        lengths[row] = prologue
        tail = u + 4 + 4 * ((slots + 1) // 2)
        p.off(u, tail - u + (12 if flag == 4 else 4 if flag else 0))
        if flag == 4:
            other = read(tail, "<III")
            check(other in rows, "chain points outside runtime table")
            check(frame == p.num(other[2] + 3, "B"), "chained frame description mismatch")
            chain[row] = other
        elif flag:
            handler = p.num(tail)
            check(executable(handler, handler + 1), "non-executable handler")
            handlers[hex(handler)] += 1

    def follow(row):
        path = [row]
        while row in chain:
            row = chain[row]
            check(row not in path, "runtime function cycle")
            path.append(row)
        return path

    for row in funcs:
        depth[len(follow(row)) - 1] += 1
    sites = {}
    for label, site in SITES.get(name, {}).items():
        check(executable(site, site + 1), "expected code at site")
        i = bisect_right(beginnings, site) - 1
        out = {"rva": hex(site), "covered": False}
        if i >= 0 and site < funcs[i][1]:
            a, b, u = funcs[i]
            trace = follow(funcs[i])
            out.update(
                covered=True,
                begin=hex(a),
                end_exclusive=hex(b),
                unwind=hex(u),
                prologue_bytes=lengths[funcs[i]],
                inside_prologue=site < a + lengths[funcs[i]],
                primary=hex(trace[-1][0]),
                chain_depth=len(trace) - 1,
            )
        sites[label] = out

    # The loader adds the delta at every declared site, including initially zero-valued words.
    relocs = list(p.relocs())
    check(relocs and all(k == 10 for _, k in relocs), "expected only AMD64 DIR64 relocations")
    locations = sorted(a for a, _ in relocs)
    check(
        all(a + 8 <= b for a, b in zip(locations, locations[1:])), "duplicate or overlapping relocations"
    )
    normal = p.image(p.base)
    high = 0x645000000
    moved = p.image(high)
    zeros = []
    for loc in locations:
        v = unpack_from("<Q", normal, loc)[0]
        actual = unpack_from("<Q", moved, loc)[0]
        if v == 0:
            zeros.append(hex(loc))
        else:
            check(p.base <= v < p.base + p.size, "unexpected nonzero relocation outside image")
        check(actual == v + high - p.base, "rebase differs")
    x, n = p.dirs[3]
    check(normal[x : x + n] == moved[x : x + n] == directory, "runtime table is not RVA-only")
    h = unpack_from("<I", p.b, 60)[0]
    end = h + 24 + unpack_from("<H", p.b, h + 20)[0] + len(p.sections) * 40
    free = p.b[end : p.header]
    return dict(
        sha256=p.sha,
        alignments=p.align,
        header_slack=len(free),
        all_slack_zero=not any(free),
        image_end=hex(p.size),
        following_page=hex((p.size + 4095) & ~4095),
        exception_table_rva=hex(x),
        exception_table_bytes=n,
        entries=len(rows),
        distinct_unwind_records=len({u for _, _, u in rows}),
        flags=dict(sorted(flags.items())),
        depths=dict(sorted(depth.items())),
        chained=len(chain),
        max_depth=max(depth),
        handlers=dict(sorted(handlers.items())),
        ordered_nonoverlap=True,
        original_base=hex(p.base),
        second_base=hex(high),
        dir64=len(relocs),
        initially_zero_dir64=zeros,
        verified_both_bases=True,
        sites=sites,
    )


def audit(root, routing):
    found = {}
    for row in routing["entries"]:
        if row["executable"]:
            for dest in row["destinations"]:
                if dest["bits"] != 64:
                    continue
                name = dest["name"]
                raw = (
                    member(root, "x64", name)
                    if row["tree"] == "package"
                    else (Path(root) / "x64-cpl" / name).read_bytes()
                )
                p = PE(raw)
                check(p.sha == dest["expanded_sha256"], "changed stock member")
                found[name] = inspect(p, name)
    check(len(found) == 9 and set(SITES) <= found.keys(), "native binary inventory")
    totals = {k: sum(d[k] for d in found.values()) for k in ("entries", "chained", "dir64")}
    totals["zeros"] = sum(len(d["initially_zero_dir64"]) for d in found.values())
    totals["sites"] = sum(len(d["sites"]) for d in found.values())
    return dict(
        scope="Stock AMD64 images. Structural checks of ranges, records, chain resolution, handlers and relocation effects. No decoded prologue verification, language-specific data validation, modified PE or OS loading.",
        totals=totals,
        images=found,
    )
