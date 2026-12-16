# Forceware 382.69

Custom NVIDIA 368.81-based graphics driver for Windows XP with additional Maxwell and Pascal desktop GPUs.

## [December 16, 2026 release](https://github.com/SupraGSX/Forceware-382.69/releases/tag/382.69-2026-12-16)

Choose the installer for your **Windows edition**. Install only one.

| Windows edition | Installer | Status |
| --- | --- | --- |
| Windows XP 32-bit | [Download x86](https://github.com/SupraGSX/Forceware-382.69/releases/download/382.69-2026-12-16/Forceware.382.69.x86.12-16-2026.exe) | Standard |
| Windows XP Professional x64 Edition SP2 | [Download x64](https://github.com/SupraGSX/Forceware-382.69/releases/download/382.69-2026-12-16/Forceware.382.69.x64.12-16-2026.exe) | Experimental |

This release adds the XP x64 installer, restores [Pascal display rotation](https://github.com/SupraGSX/Forceware-382.69/issues/34) and reduces NVIDIA Control Panel stack usage during multi-GPU startup to address RUNDLL errors.

## Install

Keep a known-working driver and a recovery option. Run the matching EXE. When upgrading, choose **Custom (Advanced) → Perform a clean installation**, then restart. Reselect the primary monitor in **Windows Display Properties** if needed.

- **x86** also supports Windows Server 2003 x86. Optional GeForce Experience is omitted on Server.
- **x64** is unsigned. Start with a backed-up test system. After extraction, `Forceware.exe` selects the setup profile automatically. Run `setup.exe` directly for the offline profile without GeForce Experience. Windows Server 2003 x64 is untested.

## Additional desktop GPUs

- **GeForce Maxwell** — GTX 970, 980, 980 Ti and GTX TITAN X, plus additional desktop OEM variants of GTX 950 and 960.
- **GeForce Pascal** — GT 1030, GTX 1050, 1050 Ti, 1060 (3/5/6 GB), 1070, 1070 Ti, 1080, 1080 Ti, TITAN X and TITAN Xp.
- **Quadro** — M4000, M5000, M6000, M6000 24GB, P400, P600, P620, P1000, P2000, P2200, P4000, P5000 and P6000.

Both packages retain their respective stock 368.81 INF entries. The x64 package includes the same 39 added desktop IDs. Some original notebook and OEM entries differ between editions. Added support excludes GP100 and GP108 models other than GT 1030. A listed ID does not establish compatibility with every board. See the [hardware ID comparison](sources/december16/x64/evidence/hardware-ids.csv).

## Features and testing

- **December 16** — The x86 rotation change passed 90°, 180°, 270° and return-to-landscape tests on a GTX 1080 Ti. The Control Panel change passed offline tests on both architectures. Live multi-GPU startup still needs confirmation.
- **XP x64** — An earlier build installed through Device Manager on a GTX 1080 Ti and passed Direct3D 9, OpenGL, CUDA and OpenCL readback tests in both 64-bit and 32-bit applications. The new rotation and startup changes have offline coverage only on x64. A full graphical installation and GP107/GP108 operation remain unverified on x64.
- **XP x86** — The November 9 base was hardware-tested on Quadro M4000, GTX 1050 Ti, GT 640 and both GDDR5 and DDR4 GT 1030. It includes Pascal initialization, power, monitoring and reset improvements, the DDR4 GT 1030 memory-clock correction, and OpenGL, CUDA, OpenCL and PhysX fixes. P620 passed earlier tests. P2200 remains unconfirmed.
- **DisplayPort** — HBR2/HBR3 selection, link training, sleep/wake recovery, 8-bit fallback and scaling within the link budget. A GTX 1050 Ti reached 3440×1440 at 175 Hz over HBR3 ×4, 8-bit RGB on x86. Automatic scaling requires a preferred timing at the requested refresh. DSC, HDR and MST remain unverified.
- **HDMI** — Limits account for the GPU, monitor and adapter. Eligible Fermi, Kepler and first-generation Maxwell paths allow up to 340 MHz. Eligible later Maxwell and Pascal paths allow up to 594 MHz. Tests on x86 reached 319.75 MHz on GT 640 and 543.5 MHz on Pascal. The ceilings are not guaranteed. DVI keeps its own limits.
- **Control Panel** — Customize, separate Scaling and Overscan pages, and View system topology with EDID loading. Full GeForce Experience operation remains unverified.

## Source and rebuilding

[Rebuild both installers](REBUILDING.md) from stock NVIDIA 368.81 and the listed firmware inputs. The guide includes SHA-256 checksums and test instructions. **382.69** is the project's custom version number.

Original project code and documentation use [GPL-3.0-only](LICENSE), with a narrow [NVIDIA integration exception](NVIDIA-EXCEPTION.txt). Distributed modifications to covered code must include corresponding source under GPLv3. NVIDIA binaries, firmware and vendor-derived material retain their existing terms.
