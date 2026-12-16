"""Retain the 11-9 topology and EDID page in the Workstation UI module only."""
from images import check
PIN="15250fbc40607d531bac5c513535043193a122993f371dd46927b7ebec2bd507"
def install(e):
    p=e.p
    check(p.sha==PIN and p.string(0x3aaa40)==b'NvCplApiGetQuadroStatus',"workstation UI input")
    check(0x18f208+p.num(0x18f204,"<i")==0x3aaa40 and 0x18f229+p.num(0x18f225,"<i")==0x4ce5c0,"native query registration")
    check(p.raw(0x18e984,4)==bytes.fromhex("4883ec28") and p.raw(0x18e99c,5)==bytes.fromhex("4883c428c3"),"native UI frame")
    # Keep the same frame, unwind bytes, epilogue and null-output failure.
    before=bytes.fromhex("4c8b0531fc3300 b801000000 4d85c0 7403 41ffd0")
    after=bytes.fromhex("b801000000 4885d2 7405 c60201 33c0")
    e.edit(0x18e988,before,after.ljust(len(before),b"\x90"),"show topology and EDID controls in this page server")
