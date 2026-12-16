"""Compare the x64 legacy B197 and new C197 paths up to simulated command submission."""
from rotation_cases import Run,PE,Path,sys,struct,BUF,CH,P,PUSH,STOP,check,json,digest
class Draw(Run):
    def render(self,cls,angle,w,h,bpp):
        assert self.run([cls],angle)[0]=='continue'
        self.slots=[];self.offset=0;self.segments=[];self.surfaces=[]
        lw,lh=(h,w) if angle&1 else (w,h)
        self.w(P+0x20,1);self.w(P+0xe8,1)
        self.w(P+0x250,lw,lh);self.w(P+0x260,bpp);self.w(P+0x670,1)
        self.w(P+0xbe0,2);self.qw(P+0xd0,P+0x8000)
        self.qw(P+0x8008,0x13000000);self.qw(P+0x8038,0x14000000)
        self.u.mem_write(STOP+0x80,b'\xc3');self.qw(P+0xe48,STOP+0x80)
        self.qw(CH+0x38,PUSH);self.w(CH+0x48,0,0x8000)
        self.w(P+0xd2c,0x80000000)
        assert self.call(0x429a0,P)==1 and self.call(0x42e40,P)==1
        assert self.surfaces==[(lw*bpp,lh),(w*bpp,h)],self.surfaces
        self.u.mem_write(BUF-8,b'precise!')
        self.u.mem_write(BUF+0x2000,b'\x91'*4096)
        self.call(0x5b0b0,P,P+0x1a0,P+0x148,angle)
        assert self.slots==[4] and len(self.segments)==2,(self.slots,len(self.segments))
        scratch=bytes(self.u.mem_read(BUF,0x2000))
        assert any(scratch[0x1630:0x1800])
        for rc in [(0,0,lw,lh),(11,21,319,121),(lw-30,lh-30,lw+30,lh+30),(lw+1,0,lw+9,8),(0,0,0,0)]:
            first=len(self.segments)
            self.w(P+0x9000,*rc)
            self.call(0x11cf0,P,P+0x9000)
            l,t,r,b=rc
            l&=~1;t&=~1;r=min(lw,(r+1)&~1);b=min(lh,(b+1)&~1)
            if l>=r or t>=b:
                assert first==len(self.segments)
                continue
            x0,y0,x1,y1=[None,(t,lw-r,b,lw-l),(lw-r,lh-b,lw-l,lh-t),(lh-b,l,lh-t,r)][angle]
            assert 0<=x0<x1<=w and 0<=y0<y1<=h
            for packet in self.segments[first:]:
                assert len(packet)==54 and packet[48::2]==(0x20010381,0x20010382,0x20010485)
                assert packet[53]==0x40030000 and packet[49]==x0|(x1<<16)
                assert packet[51]&65535==y0 and y0<packet[51]>>16<=y1
                y0=packet[51]>>16
            assert y0==y1,(rc,y0,y1)
        assert self.u.mem_read(BUF-8,8)==b'precise!'
        assert self.u.mem_read(BUF+0x2000,4096)==b'\x91'*4096
        return self.surfaces,self.segments,scratch

def test(src,final):
    check(__debug__,"tests require assertions")
    before=Draw(src,0x10000);after=Draw(final,0x180000000)
    count=blocks=0
    methods=set()
    for angle in (1,2,3):
        for w,h in [(1920,1080),(3440,1440),(1024,768)]:
            for bpp in (2,4):
                expected=before.render(0xb197,angle,w,h,bpp)
                actual=after.render(0xc197,angle,w,h,bpp)
                assert actual==expected
                for packet in actual[1]:
                    assert len(packet)%2==0
                    for hdr in packet[::2]:
                        assert hdr>>16==0x2001
                        methods.add((hdr&0x1fff)<<2)
                count+=1;blocks+=len(actual[1])-2
    return dict(comparisons=count,draws=blocks,methods=sorted(map(hex,methods)))
if __name__=='__main__':
    print(json.dumps(test(*(Path(s).read_bytes() for s in sys.argv[1:])),indent=2))
