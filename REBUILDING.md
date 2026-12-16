# Rebuilding Forceware 382.69 for Windows XP

The December 16, 2026 build produces separate x86 and experimental x64 installers. Start with stock NVIDIA 368.81. Both builds use the same November 9 x86 intermediate, which you can build locally. You do not need a previous project release.

## 1. Prepare the x86 reference

Follow [November 9 inputs and build](docs/REBUILDING-11-9.md#inputs-and-build) from the repository root. It lists the exact hashes for stock 368.81 XP x86 and the three expanded donor modules from 376.84, 382.23 and 391.35. Keep each donor in a separate directory.

```bash
python3 -B rebuild_november9.py \
  --stock inputs/368.81-desktop-winxp-32bit-international.exe \
  --quadro inputs/quadro-376.84/nvlddmkm.sys \
  --gp108 inputs/geforce-382.23/nvlddmkm.sys \
  --pascal391 inputs/geforce-391.35/nvlddmkm.sys \
  --out build-november9
```

The reference is `build-november9/Forceware 382.69 (11-9-2026).exe`, SHA-256 `bb7ff231910851827143a7a090d0e4aca5715a2ce0f26294c8d1004ea40a00f9`. The existing Docker and GitHub Actions jobs build this x86 reference. The December 16 steps below run locally.

## 2. Build the December 16 installers

The tested host uses Linux x86-64, Python 3.12 and 7-Zip 23.01 (`7z`). Keep Python assertions enabled. Use a fresh output directory for each run.

```bash
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install pefile==2024.8.26 unicorn==2.1.4 capstone==5.0.7
```

For **x86 only**, run the following command.

```bash
python3 -B rebuild_december16.py \
  --reference 'build-november9/Forceware 382.69 (11-9-2026).exe' \
  --out build-december16-x86
```

For **both architectures**, also supply `368.81-desktop-winxp-64bit-international.exe` (SHA-256 `d8634d1bc53aae11cf4c5c48b1f3a4294b89e17e7cb16ad152d1de62319a7da5`). The x64 build uses NASM 2.16.01, zlib 1.3 and MinGW-w64 GCC 13.2 with the Win32 thread model. Set `XP64_CC` to the compiler path if `x86_64-w64-mingw32-gcc-win32` is outside PATH. Allow 20 GiB of free space. The optional `--stock-x86` argument enables additional comparisons between architectures.

```bash
python3 -B rebuild_december16.py \
  --reference 'build-november9/Forceware 382.69 (11-9-2026).exe' \
  --stock-x64 inputs/368.81-desktop-winxp-64bit-international.exe \
  --stock-x86 inputs/368.81-desktop-winxp-32bit-international.exe \
  --out build-december16
```

Find the verified EXEs in the output directory under `installers/`. The builder checks the final hashes before copying either installer there. It does not install or publish the drivers.

| Installer | SHA-256 |
| --- | --- |
| `Forceware.382.69.x86.12-16-2026.exe` | `b63354f85f3d818242f68075c8ac43bb034e0bbfc7509c5552343ba609368e0d` |
| `Forceware.382.69.x64.12-16-2026.exe` | `58d5d291abd30091772024928c075992dd951016586fd4f7eab68acd01a785eb` |

## 3. What the builder checks

- [x86](sources/december16/x86/) extends the rotation class list in `nv4_disp.dll` with Pascal C197 and retains the original choices. It updates the adapter sort in `nvcpl.dll`, refreshes package dates and checks both extracted installer layers. The rotation test runs at three image bases.
- [x64](sources/december16/x64/) starts with the native 368.81 XP x64 driver and its WOW64 components. The x86 reference supplies selected data, resources and behavior checks. The build reproduces the December 14 intermediate, checks rotation and setup selection, then applies the December 16 Control Panel and package changes. The December 14 EXE and intermediate test archives are generated locally.
- Both Control Panel tests compare the original sort with the revised routine at two image bases. They reproduce the original failure under a simulated 256 KiB stack limit and compare record order, full output and preserved registers. The revised routines compare the ordering field directly, avoiding large temporary copies.
- Both builds verify the final self-extracting installer and its nested Control Panel files. The x64 checks also verify that the tested display driver and miniport match the December 16 EXE and repeat the Windows edition checks on its launcher.

These are offline checks. See the [hardware results and limits](README.md#features-and-testing) for what has run on a GPU. Live multi-GPU startup still needs confirmation on both editions.

Original project code uses [GPL-3.0-only](LICENSE) with the [NVIDIA integration exception](NVIDIA-EXCEPTION.txt). NVIDIA binaries and firmware retain their existing terms.
