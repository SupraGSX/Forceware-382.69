"""Build an XP x64 GUI entry point without a runtime redistributable."""
import os
from pathlib import Path
import subprocess
from struct import unpack_from

def build(path):
    cc = os.environ.get("XP64_CC", "x86_64-w64-mingw32-gcc-win32")
    flags = ["-B"+str(Path(cc).parent)+"/"] if "/" in cc else []
    subprocess.run([cc,*flags,"-std=c11","-Os","-Wall","-Wextra","-Werror","-s",
        "-nostdlib","-mwindows","-ffreestanding","-fno-ident",
        "-Wl,-e,start,--no-insert-timestamp,--major-subsystem-version,5,"
        "--minor-subsystem-version,2,--major-os-version,5,--minor-os-version,2",
        "-o",str(path.resolve()),"forceware.c","-lkernel32","-ladvapi32","-luser32"],
        cwd=Path(__file__).resolve().parent,check=True)
    data = path.read_bytes()
    op = unpack_from("<I",data,60)[0]+24
    if (unpack_from("<H",data,op-20)[0] != 0x8664 or
        unpack_from("<6H",data,op+40) != (5,2,0,0,5,2) or
        unpack_from("<H",data,op+68)[0] != 2):
        raise ValueError("expected XP AMD64 GUI executable")
