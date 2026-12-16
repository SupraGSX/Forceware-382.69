/* AMD64 implementation of sources/control-panel/sidebar.s in the 11-9 release.
 * A separate COM identity selects the overscan child. Display and EDID
 * descriptors, choice enumeration, Apply and undo stay entirely native. */
typedef unsigned u32;
typedef unsigned long long size64;
typedef unsigned short u16;
typedef unsigned char u8;
typedef int HRESULT;
typedef struct Unknown Unknown;
typedef struct {
    HRESULT (*query)(Unknown *, const void *, Unknown **);
    u32 (*add)(Unknown *);
    u32 (*release)(Unknown *);
} Vtbl;
struct Unknown { const Vtbl *v; };
typedef struct {
    u32 cb;
    u16 *title;
    int width, height;
    u16 *doc, *help;
    u32 context;
} Page;
_Static_assert(__builtin_offsetof(Page,title)==8 && __builtin_offsetof(Page,doc)==24 &&
               __builtin_offsetof(Page,help)==32 && sizeof(Page)==48,"AMD64 PROPPAGEINFO");
extern const Vtbl *original_table(void);
extern const Vtbl *alternate_table(void);
extern int create_native(void *, const void *, Unknown **);
extern int native_info(Unknown *, Page *);
extern int native_route(const u32 *);
extern int query_setting(u32, const u32 *, u32, u32 *, size64);
extern void *allocate(size64);
extern void release_mem(void *);
static const u32 iid_unknown[4]={0,0,0xc0,0x46000000};

int create_overscan(void *outer,const void *iid,Unknown **out) {
    if (outer) {
        if (out) *out=0;
        return (int)0x80040110;
    }
    int hr=create_native(0,iid,out);
    if (hr<0 || !out || !*out) return hr;
    Unknown *iface=*out,*root=0;
    int res=iface->v->query(iface,iid_unknown,&root);
    if (res>=0) {
        if (root && root->v==original_table()) {
            root->v=alternate_table();
            root->v->release(root);
            return hr;
        }
        res=(int)0x8000ffff;
        if (root) root->v->release(root);
    }
    iface->v->release(iface);
    *out=0;
    return res;
}
static int available(Unknown *self) {
    /* Fourth subpage, status byte preceding the native child pointer. */
    return ((const u8 *)self)[0x338+3*24-4]!=0;
}
int digital_display(const u32 *display) {
    u32 row[5]={0};
    if (!display || display[1]>=4 || query_setting(0,display,2,row,sizeof(row))) return 0;
    u32 value=row[1+display[1]];
    return !(value&0x10) && (value&0xc0)!=0;
}
int digital_result(void *unused,const u32 *display) {
    (void)unused;
    return digital_display(display)?0:(int)0x80004027;
}
int route_panel(const u32 *display,Unknown *owner) {
    if (owner->v==alternate_table()) return available(owner)?3:4;
    return digital_display(display)?1:native_route(display);
}
static void replace(u16 **dest,const u16 *text,unsigned bytes) {
    u16 *p=allocate(bytes);
    if (!p) return;
    for (unsigned j=0;j<bytes/2;j++) p[j]=text[j];
    release_mem(*dest);
    *dest=p;
}
int page_info(Unknown *self,Page *page) {
    int hr=native_info(self,page);
    if (hr<0 || !page) return hr;
    int other=self->v==alternate_table();
    if (other && !available(self)) {
        release_mem(page->title);
        page->title=0;
        release_mem(page->doc);
        page->doc=0;
        release_mem(page->help);
        page->help=0;
        return (int)0x80004027;
    }
    static const u16 scaling[]=L"Adjust desktop scaling";
    static const u16 overscan[]=L"Adjust overscan";
    const u16 *label=other?overscan:scaling;
    unsigned bytes=other?sizeof(overscan):sizeof(scaling);
    replace(&page->title,label,bytes);
    replace(&page->help,label,bytes);
    return hr;
}
