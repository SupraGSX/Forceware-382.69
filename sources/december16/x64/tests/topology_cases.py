"""Check the EDID page decision including one-byte output and null cases."""
from fixtures import CPU
from images import check
from itertools import product

def probe(p,moved):
    c=CPU(p,moved)
    buf=c.mem+0xf000
    result=[]
    for idx,use,init in product((0,1,2,3,0xffffffff),(0,1),(0,1,0xff)):
        c.w(buf-8,b"\x6a"*8+bytes([init])+b"\x19"*8)
        c.prepare(idx,buf*use)
        before=[c.rr(r) for r in c.nonvol]
        check(c.run(0x18e984 if c.wide else 0x11658b)==c.end and c.rr(c.sp)==c.top+c.p.ptr,"topology return")
        check(before==[c.rr(r) for r in c.nonvol],"saved register")
        observed=c.r(buf-8,17)
        check(observed==b"\x6a"*8+bytes([1 if use else init])+b"\x19"*8 and c.rr(c.ax)==1-use,"page contract")
        result.append((observed,c.rr(c.ax)))
    return result
def compare(ref,native,meta,moved):
    a=probe(ref,moved)
    check(a==probe(native,moved),"workstation UI mismatch")
    return dict(eligibility=len(a),rebase=moved)
