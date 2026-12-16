"""GP107 BIOS-specific workarounds tested against the shipped x86 entries."""
from itertools import product
from falcon import Machine,check,U

class Errata(Machine):
    def __init__(self,pe,moved,meta):
        super().__init__(pe,moved,int(meta["dpu"]["provider"],16))
        a=self.wide
        self.bios=self.mem+0x6000
        self.wpm=self.mem+0x9000
        self.ctx=self.mem+0xc000
        self.out=self.mem+0xd000
        self.item=self.mem+0xe000
        self.put(self.g+(0x1f98 if a else 0x16c8),self.wpm)
        self.put(self.ctx+(0x20 if a else 0x18),self.g)
        self.put(self.ctx+(0x10 if a else 12),self.out)
        self.h(0x470e0 if a else 0x460d10,self.copy,3)
        self.h(0x616c0 if a else 0x477860,lambda x,y:0,2)
        self.next=self.stub(self.iterate,3)
        self.put(self.item+(0x20 if a else 0x14),self.stub(self.emit,3))
    def identity(self,die,project,sku,build,chip=0):
        a=self.wide
        self.setlate(die)
        self.put(self.g+(0x1ea8 if a else 0x1650),self.bios if project else 0)
        self.d(self.bios+(0x94c if a else 0x548),build)
        self.d(self.bios+(0xd50 if a else 0x94c),chip)
        self.d(self.bios+(0xd5a if a else 0x956),project)
        self.d(self.bios+(0xd5f if a else 0x95b),sku)
    def iterate(self,group,index,flags):
        check(group==self.group and not (flags&255),"group iterator")
        if self.r(index,1)==b"\xff":
            self.byte(index,2)
            return self.item
        return 0
    def emit(self,g,obj,out):
        check((g,obj,out)==(self.g,self.item,self.out+0x30+2*0x4c),"INFO row")
        self.d(out,0x5973)
        return self.error
    def info(self,die,bios,ver,tag,error):
        self.identity(die,*bios)
        a=self.wide
        v=self.wpm+(0x19d0 if a else 0x10a0)
        self.group=v+0x58
        self.error=error
        self.w(v,bytes(range(88)))
        self.byte(v,ver)
        self.d(self.group,4)
        self.byte(self.group+4,1)
        self.put(self.group+(0x70 if a else 0x44),self.next)
        buf=self.out
        self.w(buf-8,b"\x9a"*0xe8c)
        if tag:self.w(buf+45,b"G1\x07" if tag==1 else b"G1\x08")
        rc=self.call(0x36c920 if a else 0x708300,self.ctx)
        check(rc==error,("INFO result",rc,error))
        check(self.r(buf-8,8)==self.r(buf+0xe7c,8)==b"\x9a"*8,"INFO bounds")
        return self.r(buf,0xe7c)

def verify(old,new,moved,meta):
    t=[Errata(p,moved,meta) for p in (old,new)]
    boards=[(0,0,0)]
    for project,lim,skus in ((0x30313247,22556257,[0x30303030,0x31303030,0x32303030]),
                             (0x32313247,22887195,[0x30303530,0x31303530,0x32303530,0x33303530])):
        for sku,build in product(skus,(lim-1,lim)):
            boards.append((project,sku,build))
    count=0
    for case in product((2,7,8),boards,(0x2f,0x30,0x41),(0,1,2),(0,0x3a)):
        x,y=[c.info(*case) for c in t]
        check(x==y,(case,[(i,a,b) for i,(a,b) in enumerate(zip(x,y)) if a!=b][:10]))
        count+=1
    return dict(info=count,**selected(old,new,moved,meta))
class Constructed(Errata):
    def __init__(self,pe,moved,meta):
        super().__init__(pe,moved,meta)
        import providers as pr
        a=self.wide
        self.methods={}
        table=pr.registration(self)[0x3b]
        for k,row,i in (("bus",4,1),("clock",8,87),("perf",50,17),("power",55,17)):
            _,out=pr.initialize(self,table,row*4,7)
            self.methods[k]=self.ptr(out+i*pe.ptr)-self.base
        self.w(self.wpm,bytes(0x2000))
        self.u.mem_map(self.mem+0x20000,0x40000)
        self.perf=self.mem+0x21000
        self.clk=self.mem+0x10000
        self.put(self.g+(0x1e80 if a else 0x163c),self.perf)
        self.put(self.g+(0x1f98 if a else 0x16c8),self.wpm)
        self.put(self.g+(0x380 if a else 0x1c0),self.stub(self.write_reg,5))
        self.put(self.g+(0x3b8 if a else 0x1dc),self.stub(self.read_reg,4))
        self.lookup=self.stub(self.get_obj,2)
        for kind,r,s,n in (("bus",0x310050,0x6b97a0,3),("clock",0x2c9080,0x680bf0,2),
                ("mclk",0x2e6aa0,0x697260,2),("perf",0x332d50,0x6d7140,2),
                ("power",0x395500,0x4b09d0,4),("parse",0x4878c0,0x7f3b90,3)):
            def original(*args,label=kind):
                check(label==self.kind or (label=="mclk" and self.kind=="clock"),"method slot")
                check(tuple(args)==self.args,("native arguments",label,args,self.args))
                self.events.append(label)
                return self.error
            self.h(r if a else s,original,n)
    def read_reg(self,g,x,y,reg):
        check((g,x&U,y&U)==(self.g,0,0),"read owner")
        self.events.append(("read",reg&U))
        return self.regval
    def write_reg(self,g,x,y,reg,value):
        check((g,x&U,y&U)==(self.g,0,0),"write owner")
        self.events.append(("write",reg&U,value&U))
    def get_obj(self,group,index):
        check(group==self.objects,"object group")
        index&=255
        self.events.append(index)
        if self.mode=="missing" and len(self.events)==3:return 0
        p=self.mem+0x48000+index*0x100
        self.w(p,b"\x96"*0xa0)
        self.byte(p,0 if self.mode=="type" else 9 if self.kind=="power" else 3)
        return p
    def invoke(self,kind,error,*args):
        self.kind=kind
        self.error=error
        self.args=(self.g,)+args
        if kind=="parse":
            if self.wide:
                self.frame(rcx=self.g,rdx=args[0],r8=args[1])
                self.advance(0x3d824d,0x3d8252)
            else:
                sp=self.frame()
                for i,v in enumerate(self.args):self.put(sp+4*i,v)
                self.advance(0x762fec,0x762ff1,12)
            r=self.rr(self.ax)
        else:r=self.call(self.methods[kind],*self.args)
        return (None if kind=="clock" else r&U),tuple(self.events)
    def hardware(self,kind,die,pci,regval,error,owner):
        self.identity(die,0,0,0)
        a=self.wide
        self.put(self.g+(0x1e70 if a else 0x1634),self.clk if owner else 0)
        self.d(self.g+(0xc60 if a else 0x6c4),pci<<16)
        self.regval=regval
        if kind=="bus":return self.invoke(kind,error,self.clk,7)
        return self.invoke(kind,error,self.clk)
    def boost(self,die,bios,error,count,index):
        self.identity(die,*bios)
        addr=self.perf+(0x2325c if self.wide else 0x218bc)
        self.d(addr,count)
        self.byte(addr+27,index)
        return self.invoke("perf",error,self.perf),self.r(addr+27,1)
    def tables(self,kind,die,bios,error,mode):
        self.identity(die,*bios)
        a=self.wide
        self.mode=mode
        if kind=="power":
            h=self.objects=self.wpm+(0xf20 if a else 0x7e8)
            self.d(h,0 if mode=="empty" else 2)
            self.put(h+(0x68 if a else 0x40),self.lookup)
            mon=h-(8 if a else 4)
            rc=self.invoke("power",error,self.wpm,mon+(mode=="foreign"),self.out)
            fields=(0x74,0x7c) if a else (0x4c,0x54)
        else:
            v=self.perf+(0x6180 if a else 0x5a98)
            e=self.objects=self.perf+(0x63a0 if a else 0x5bb8)
            for h in (v,e):
                self.byte(h+4,0 if mode=="empty" else 1)
                self.byte(h+(0x19 if a else 0x11),255 if mode=="invalid" else 10)
            self.put(e+(0x68 if a else 0x40),self.lookup)
            rc=self.invoke("parse",error,self.bios,v+(mode=="foreign"))
            fields=(0x44,0x48,0x70,0x78) if a else (40,44,68,76)
        return rc,[tuple(self.i(self.mem+0x48000+0x100*i+j) for j in fields)
                   for i in self.events[1:] if isinstance(i,int)]

def selected(old,new,moved,meta):
    t=[Constructed(p,moved,meta) for p in (old,new)]
    count={}
    boards=[(0,0,0,0)]
    for project,chip,limits in ((0x30313247,0,[21260219,21323487]),
            (0x34303932,0x00353237,[21275766,21343935]),(0x34303932,0x00303537,[21275745])):
        for sku,lim,delta in product((0x30303030,0x31303030,0x32303030),limits,(-1,0)):
            boards.append((project,sku,lim+delta,chip))
    for name,choices in (("hardware",(("bus","clock"),(7,8,4),(0x1cb3,0x1c82),
              (0,0xdb504109,0x73a049fe),(0,0x56),(False,True))),
            ("boost",((7,8),boards,(0,0x51),(0,2,255),(0,1,2,255))),
            ("tables",(("power","parse"),(7,8),boards,(0,0x40),
                        ("ok","missing","type","invalid","foreign","empty")))):
        count[name]=0
        for case in product(*choices):
            x,y=[getattr(c,name)(*case) for c in t]
            check(x==y,(name,case,x,y))
            count[name]+=1
    return count
