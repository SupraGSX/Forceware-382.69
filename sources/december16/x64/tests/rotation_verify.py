"""Check the final XP AMD64 EXE and Have Disk files against the tested display baseline."""
from pathlib import Path
import json,sys,struct,zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"tests"),str(ROOT/"src")]
from rotation64 import PE,check,digest,ORDER,LEGACY
from fixtures import CPU
from interfaces import information
import providers,rotation_cases,rotation_draw

def families(mini,original,updated):
    ref=rotation_cases.Run(original,0x10000)
    fresh=rotation_cases.Run(updated,0x180000000)
    results={}
    for moved in [False,True]:
        c=CPU(PE(mini),moved)
        tables=providers.registration(c)
        for idx,die in {0x36:0,**providers.DIES}.items():
            ctor,methods=providers.initialize(c,tables[idx],0x6c,die)
            getter=c.ptr(methods+0x268)
            out=c.mem+0x8000
            rows=c.call(getter-c.base,out)
            count=c.i(out)
            assert 50<=count<=128
            classes=[c.i(rows+8*j) for j in range(count)]
            assert not set(classes).intersection(LEGACY)
            assert set(classes).intersection(ORDER)==({0xc197} if die else set())
            assert ref.run(classes,0)==fresh.run(classes,0)
            for turn in (1,2,3):
                old=ref.run(classes,turn);new=fresh.run(classes,turn)
                assert old[0]==0 and not old[3]
                if die:
                    assert new[:4]==("continue",0xc197,0xabc,[0xc197])
                    masked=[v for v in classes if v!=0xc197]
                    assert ref.run(masked,turn)==fresh.run(masked,turn)
                else:assert new==old and 0xc097 in classes
            key="GP10%d"%die
            row=dict(initializer=hex(ctor-c.base),getter=hex(getter-c.base),
                     list_rva=hex(rows-c.base),count=count,selected=hex(new[1]))
            if moved:assert row==results[key]
            results[key]=row
    return results

def verify(checkpoint,extracted,disk):
    check(__debug__,"tests require assertions")
    src=checkpoint.read_bytes()
    new=(extracted/"nv4_disp.dll").read_bytes()
    mini=(extracted/"nv4_mini.sys").read_bytes()
    report=json.loads((ROOT/"evidence/release-name.json").read_bytes())
    with zipfile.ZipFile(disk) as z:
        assert z.read("Display.Driver/nv4_disp.dll")==new
        assert z.read("Display.Driver/nv4_mini.sys")==mini
        info=json.loads(z.read("package.json"))
        assert info["installer"]==report["sha256"] and info["rotation_issue"]==34
        assert info["inf"]==digest(z.read('Display.Driver/nv4_dispi.inf'))
        assert len(z.namelist())==len(info["members"])+2
        for item in info["members"].values():
            assert digest(z.read("Display.Driver/"+item["file"]))==item["stored_sha256"]
    assert information(PE(src))==information(PE(new))
    assert digest(mini)==json.loads((ROOT/"evidence/layout.json").read_bytes())["package"]["Display.Driver/nv4_mini.sys"]
    result=rotation_cases.test(src,new)
    result["miniport"]=digest(mini)
    result["families"]=families(mini,src,new)
    result.update(rotation_draw.test(src,new))
    return result

if __name__=="__main__":
    print(json.dumps(verify(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
