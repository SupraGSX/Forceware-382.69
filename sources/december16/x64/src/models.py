"""Parse XP driver INF model and named installation entries."""
import re
from pathlib import Path
from images import check

def sections(path):
    out = {}
    section = ""
    for line in path.read_text("cp1252").splitlines():
        line = line.split(";", 1)[0].strip()
        if line.startswith("["):
            section = line.strip("[]").strip()
        elif line:
            out.setdefault(section, []).append(line)
    return out


def display(root, label):
    model = re.compile(
        r"%([^%]+)%\s*=\s*(\w+)\s*,\s*(PCI\\VEN_10DE&DEV_([0-9A-F]{4})(?:&SUBSYS_[0-9A-F]{8})?)", re.I
    )
    keyval = re.compile(r'([^=\s]+)\s*=\s*"([^"]*)"')
    folder = Path(root) / label / "Display.Driver"
    ids = {}
    files = sorted(folder.glob("*.inf"))
    for file in files:
        tab = sections(file)
        names = {m[1]: m[2] for lines in tab.values() for s in lines if (m := keyval.fullmatch(s))}
        for section, lines in tab.items():
            for line in lines:
                if not line.startswith("%") or "PCI\\VEN_10DE" not in line.upper():
                    continue
                m = model.fullmatch(line)
                check(m and m[3] not in ids, "unparsed or duplicate device mapping")
                ids[m[3]] = dict(
                    token=m[1],
                    install=m[2],
                    name=names.get(m[1], ""),
                    device=m[4],
                    inf=file.name,
                    model_section=section,
                )
    n = sum(z["inf"] == "nv4_dispi.inf" for z in ids.values())
    return ids, dict(
        display_infs=len(files),
        hardware_ids=len(ids),
        device_ids=len({v["device"] for v in ids.values()}),
        main_inf_models=n,
    )


def variants(tab, name):
    return {k[len(name) :]: v for k, v in tab.items() if k == name or k.startswith(name + ".")}
