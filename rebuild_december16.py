"""Build the December 16 XP installers in a new directory. No installation or publishing."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "sources" / "december16"
X86, X64 = SRC / "x86", SRC / "x64"
REFERENCE = "bb7ff231910851827143a7a090d0e4aca5715a2ce0f26294c8d1004ea40a00f9"
OUTPUTS = {
    "x86": "b63354f85f3d818242f68075c8ac43bb034e0bbfc7509c5552343ba609368e0d",
    "x64": "58d5d291abd30091772024928c075992dd951016586fd4f7eab68acd01a785eb",
}


def verify(path, expected):
    with path.open("rb") as f:
        actual = hashlib.file_digest(f, "sha256").hexdigest()
    if actual != expected:
        raise ValueError(f"Unexpected SHA-256 for {path.name}: {actual}")


def run(*args, cwd):
    subprocess.run([sys.executable, "-B", *args], cwd=cwd, check=True)


def extract(source, dest, *names):
    subprocess.run(["7z", "x", "-o"+str(dest), source, *names],
                   stdout=subprocess.DEVNULL, check=True)


def x86(reference, work):
    baseline = work / "november9"
    extract(reference, baseline, "Display.Driver/nv4_disp.dll", "Display.Driver/NvCplSetupInt.exe")
    extract(baseline / "Display.Driver/NvCplSetupInt.exe", baseline / "control", "nvcpl.dll")
    build = work / "x86"
    run(X86 / "build.py", reference, build, cwd=work)
    exe = build / "Forceware 382.69 (12-16-2026).exe"
    verify(exe, OUTPUTS["x86"])
    run(X86 / "test_rotation.py", baseline / "Display.Driver/nv4_disp.dll",
        build / "readback/Display.Driver/nv4_disp.dll", cwd=work)
    run(X86 / "test_panel.py", baseline / "control/nvcpl.dll",
        build / "control-readback/nvcpl.dll", cwd=work)
    return exe


def x64(stock, reference, original, work):
    build = work / "amd64"
    extra = ["--stock-x86", original] if original else []
    run(X64 / "reproduce.py", stock, reference, build, *extra, cwd=work)
    intermediate = build / "distribution/Forceware 382.69 x64 (12-14-2026).exe"
    final = work / "x64"
    final.mkdir()
    run(X64 / "update1216.py", intermediate, cwd=final)
    exe = final / "Forceware 382.69 x64 (12-16-2026).exe"
    verify(exe, OUTPUTS["x64"])
    # The last stage updates its staging tree in place. Use the original
    # Control Panel and the exact readback from the new EXE for comparison.
    previous = build / "checkpoint/control-check/nvcpl.dll"
    run(X64 / "test_rhdf64.py", previous, final / "control-readback/nvcpl.dll", cwd=final)
    readback = final / "package-readback"
    # The previous stage tested the rotation DLL and miniport against the
    # same two members in its desktop package.
    with zipfile.ZipFile(build / "distribution/Have-Disk.zip") as disk:
        for name in ("Display.Driver/nv4_disp.dll", "Display.Driver/nv4_mini.sys"):
            verify(readback / name, hashlib.sha256(disk.read(name)).hexdigest())
    selector = subprocess.check_output(
        [sys.executable, "-B", X64 / "tests/setup_selector.py", readback / "Forceware.exe"],
        cwd=final)
    expected = json.loads((X64 / "evidence/setup-selector.json").read_text())
    result = json.loads(selector)
    if (result["cases"], result["imports"]) != (expected["cases"], expected["imports"]):
        raise ValueError("December 16 OS selection differs from the reference")
    print(len(result["cases"]), "launcher cases passed")
    return exe


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True, help="November 9 x86 installer")
    parser.add_argument("--out", type=Path, required=True, help="new output directory")
    parser.add_argument("--stock-x64", type=Path, help="also build XP x64 using this stock 368.81 installer")
    parser.add_argument("--stock-x86", type=Path, help="check x64 mappings against stock XP x86 368.81")
    args = parser.parse_args()
    if not __debug__ or sys.flags.optimize:
        parser.error("run with assertions enabled")
    if args.stock_x86 and not args.stock_x64:
        parser.error("--stock-x86 is an optional cross-check for --stock-x64")
    reference = args.reference.resolve()
    verify(reference, REFERENCE)
    work = args.out.resolve()
    work.mkdir(parents=True, exist_ok=False)
    installers = {"x86": x86(reference, work)}
    if args.stock_x64:
        stock86 = args.stock_x86.resolve() if args.stock_x86 else None
        installers["x64"] = x64(args.stock_x64.resolve(), reference, stock86, work)
    release = work / "installers"
    release.mkdir()
    for arch, source in installers.items():
        dest = release / f"Forceware.382.69.{arch}.12-16-2026.exe"
        shutil.copyfile(source, dest)
        verify(dest, OUTPUTS[arch])
        print(OUTPUTS[arch], dest.name)


if __name__ == "__main__":
    main()
