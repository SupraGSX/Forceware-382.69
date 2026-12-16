"""Build December 16 x86 from the verified November 9 package in a fresh directory."""
import argparse
import datetime
from pathlib import Path
import struct

from patch_rotation import patch as rotate
from panel import patch as startup
from rebuild import checksum, digest, inventory, repack, require, run7z

REFERENCE = 'bb7ff231910851827143a7a090d0e4aca5715a2ce0f26294c8d1004ea40a00f9'
EXPECTED = 'b63354f85f3d818242f68075c8ac43bb034e0bbfc7509c5552343ba609368e0d'
DAY = datetime.date(2026, 12, 16)
EPOCH = int(datetime.datetime(2026, 12, 16, 12, tzinfo=datetime.timezone.utc).timestamp())
TITLE = 'Forceware 382.69 (12-16-2026)'
NESTED = 'Display.Driver/NvCplSetupInt.exe'
NOTES = TITLE + """

- Restored display rotation on Pascal GPUs.
- Reduced Control Panel stack use during multi-GPU startup to address RUNDLL errors.

When upgrading, select Custom (Advanced), perform a clean installation and restart XP.
"""


def update(path, name, control):
    original = path.read_bytes()
    data = original
    if control and name == 'nvcpl.dll':
        data, _ = startup(data)
    if not control and name == 'Display.Driver/nv4_disp.dll':
        data, _ = rotate(data)
    if data.startswith(b'MZ'):
        # Only the project's November 9 PE files have this COFF timestamp.
        pos = struct.unpack_from('<I', data, 60)[0] + 8
        if struct.unpack_from('<I', data, pos)[0] != 1794225600:
            require(data == original, 'Unexpected input timestamp')
            return
        data = bytearray(data)
        struct.pack_into('<I', data, pos, EPOCH)
        for enc in ('ascii', 'utf-16le'):
            data = data.replace('Nov  9 2026'.encode(enc), 'Dec 16 2026'.encode(enc))
        struct.pack_into('<I', data, pos+80, checksum(data, pos+80))
    elif name == 'Documentation/Forceware-382.69.md':
        lines = data.decode().splitlines()
        lines[4] = '**Build 12-16-2026**'
        lines[6] = 'Restores Pascal display rotation and reduces Control Panel stack use during multi-GPU startup.'
        data = ('\n'.join(lines)+'\n').encode()
    elif name == 'BUILD-NOTES.txt':
        data = NOTES.encode()
    elif path.suffix.lower() in ('.inf', '.cfg', '.nvi', '.txt'):
        data = data.replace(b'11/09/2026', b'12/16/2026').replace(b'11-9-2026', b'12-16-2026')
        data = data.replace(b'2026-11-09', b'2026-12-16')
    if data != original:
        path.write_bytes(data)


def build(source, out):
    raw = source.read_bytes()
    require(digest(raw) == REFERENCE, 'Expected the November 9 x86 release')
    out.mkdir(parents=True, exist_ok=False)
    package, panel = out/'package', out/'control'
    nested = package/NESTED

    def extract(src, dst):
        run7z('7z', ['x', '-o'+str(dst), str(src)], out/(dst.name+'.log'))

    def pack(stub, tree, dst, name):
        repack('7z', stub, tree, dst, out/(name+'.7z'), out/(name+'.log'),
               build_date=DAY, archive_mode=0o755)

    extract(source, package)
    extract(nested, panel)
    for root, count in [(package, 638), (panel, 469)]:
        files = inventory(root)
        require(len(files) == count, 'Unexpected package inventory')
        for name in files:
            if root/name != nested:
                update(root/name, name, root == panel)
    pack(nested.read_bytes(), panel, nested, 'inner')
    manifest = ''.join(h+'  '+n+'\n' for n, h in sorted(inventory(package).items())
                       if n != 'SHA256SUMS.txt')
    (package/'SHA256SUMS.txt').write_bytes(manifest.encode())
    title = b'Forceware 382.69 (11-9-2026)'
    require(raw.count(title) == 3, 'Unexpected setup title')
    exe = out/(TITLE+'.exe')
    pack(raw.replace(title, TITLE.encode()), package, exe, 'outer')
    extract(exe, out/'readback')
    extract(out/'readback'/NESTED, out/'control-readback')
    require(inventory(package) == inventory(out/'readback'), 'Outer readback mismatch')
    require(inventory(panel) == inventory(out/'control-readback'), 'Control Panel readback mismatch')
    result = digest(exe.read_bytes())
    print(result, exe.name)
    require(result == EXPECTED, 'Installer differs. Check 7-Zip version and file modes.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    build(args.reference.resolve(), args.out.resolve())
