#include "board391.h"
/* Port of the 11-9 variable and equation converters. The graph has no host pointers.
 * Native 382.23: 4D83C0 dependency masks, 4D88A4 fuse records,
 * 518E5E single input, 5116A4 temperature, 511292 derived variables.
 * XP: 83EE40/86B340/83F830/86B3A0/86B630.
 * No captured board values, donor context offsets, or firmware acknowledgments.
 * Only the observed object types are supported. Unknown/cyclic graphs fail.
 */
typedef unsigned char u8;
typedef unsigned int u32;
struct scratch {u32 vd[32],ed[255];u8 vs[32],es[255];};
static u32 read32(const u8 *p){return (u32)p[0]|(u32)p[1]<<8|(u32)p[2]<<16|(u32)p[3]<<24;}
static void write32(u8 *p,u32 x){for(u32 i=0;i<4;i++)p[i]=(u8)(x>>(i*8));}
static void copy(u8 *d,const u8 *s,u32 n){for(u32 i=0;i<n;i++)d[i]=s[i];}
static int eqvalid(const u8 *e,u32 i){return i<255 && ((e[4+i/8]>>(i%8))&1);}
/* The native dependency of an individual equation excludes its own next link.
 * A branch input depends on every equation in that input's linked chain.
 * See native 4D8F5A,511988,4D8F92 and captured masks for this distinction. */
static int chain(const u8 *e,struct scratch *s,u32 i,u32 *mask){
 for(u32 steps=0;i!=255 && steps<255;steps++){
  if(!eqvalid(e,i))return -1;
  if(!s->es[i])return 0;
  *mask|=s->ed[i];i=e[48+i*32+2];
 }
 return i==255?1:-1;
}
static u32 gp107_vfe_382_format(const u8 *v,const u8 *e,u8 *out,struct scratch *s){
 if(!v||!e||!out||!s||v[0]!=1||e[0]!=2||(e[35]&128))return 0x1f;
 u32 mask=read32(v+4),missing=0;
 for(u32 i=0;i<sizeof(*s);i++)((u8*)s)[i]=0;
 for(u32 i=0;i<0x1210;i++)out[i]=0;
 copy(out,v,16);
 for(u32 i=0;i<32;i++)if(mask&(1u<<i)){
  u8 t=v[16+i*96];
  if(t==7||t==8||t==9){s->vd[i]=1u<<i;s->vs[i]=1;}
  else if(t==2||t==3)missing++;
  else return 0x1f;
 }
 for(u32 pass=0;missing && pass<32;pass++){
  u32 progress=0;
  for(u32 i=0;i<32;i++)if((mask&(1u<<i))&&!s->vs[i]){
   const u8 *a=v+16+i*96;u32 l=a[12],r=a[13];
   if(l>=32||r>=32||!(mask&(1u<<l))||!(mask&(1u<<r)))return 0x1f;
   if(s->vs[l]&&s->vs[r]){s->vd[i]=s->vd[l]|s->vd[r];s->vs[i]=1;missing--;progress++;}
  }
  if(!progress)return 0x1f;
 }
 if(missing)return 0x1f;
 for(u32 i=0;i<255;i++)if(eqvalid(e,i))missing++;
 for(u32 pass=0;missing && pass<255;pass++){
  u32 progress=0;
  for(u32 i=0;i<255;i++)if(eqvalid(e,i)&&!s->es[i]){
   const u8 *a=e+48+i*32;u32 vi=a[1],m;
   if(vi>=32||!s->vs[vi]||a[0]<1||a[0]>3)return 0x1f;
   m=s->vd[vi];
   if(a[0]!=3){int l=chain(e,s,a[13],&m),r=chain(e,s,a[14],&m);if(l<0||r<0)return 0x1f;if(!l||!r)continue;}
   s->ed[i]=m;s->es[i]=1;missing--;progress++;
  }
  if(!progress)return 0x1f;
 }
 if(missing)return 0x1f;
 for(u32 i=0;i<32;i++)if(mask&(1u<<i)){
  const u8 *a=v+16+i*96;u8 *b=out+16+i*144;u32 vm=0;
  copy(b,a,12);copy(b+48,a+12,8);
  for(u32 j=0;j<32;j++)if(s->vs[j]&&(s->vd[j]&(1u<<i)))vm|=1u<<j;
  write32(b+12,vm);
  for(u32 j=0;j<255;j++)if(s->es[j]&&(s->ed[j]&(1u<<i)))b[16+j/8]|=1u<<(j%8);
  if(a[0]==7){
   copy(b+56,a+20,12);write32(b+68,a[32]);copy(b+72,a+33,2);
   copy(b+76,a+36,32);write32(b+108,a[68]);copy(b+112,a+69,2);copy(b+116,a+72,16);
  }else if(a[0]==8)copy(b+56,a+20,16);
 }
 return 0;
}

/* 391 keeps 0x90-byte variable records but moves fuse metadata from 0x58 to 0x88.
 * Captured native391 P620 group0 is the independent byte oracle; all other
 * converter fields retain the established semantic382 mapping.
 */
static u32 gp107_vfe_convert(const u8*v,const u8*e,u8*out,struct scratch*s){
 u32 r=gp107_vfe_382_format(v,e,out,s);if(r)return r;
 u32 mask=read32(v+4);for(u32 i=0;i<32;i++)if((mask&(1u<<i))&&v[16+i*96]==7){u8*b=out+16+i*144;write32(b+136,read32(b+88));write32(b+88,0);}return 0;
}
/* 391 inserts reserved alignment into the common equation record header.
 * Reject unknown types or nonzero discarded tail rather than truncate data.
 */
static u32 gp107_equations_convert(const u8*src,u8*out){
 if(!src||!out||src[0]!=2||(src[35]&128))return 0x1f;
 for(u32 i=0;i<255;i++)if(eqvalid(src,i)){const u8*a=src+48+i*32;if(a[0]<1||a[0]>3||read32(a+28))return 0x1f;}
 for(u32 i=0;i<0x2010;i++)out[i]=0;copy(out,src,48);
 for(u32 i=0;i<255;i++)if(eqvalid(src,i)){const u8*a=src+48+i*32;u8*b=out+48+i*32;b[0]=a[0];b[2]=a[1];b[3]=a[2];b[4]=a[3];copy(b+8,a+4,24);}return 0;
}
/* The serializer needs its real host group and GPU. Only the XP payload is
   temporary. Leave the driver's own live group and request unchanged. */
extern U serialize_equations391(B*,B*,B*);
_Static_assert(sizeof(struct scratch)<=0xf00,"VFE workspace");
U vfe_table391(B*g,B*h,const B*src,B*dst){
    if(h[33])return gp107_equations_convert(src,dst);
    B*eq=h+0x220;
    if(eq[32]!=19||eq[33]!=1||D(eq,44)!=0x2010)return 0x1f;
    B*scratch=new_pool391(0,0x3000,0x37455646);
    if(!scratch)return 0x51;
    zero391(scratch,0x3000);
    U rc=serialize_equations391(g,eq,scratch);
    if(!rc)rc=gp107_vfe_convert(src,scratch,dst,(struct scratch*)(scratch+0x2100));
    free_pool391(scratch);
    return rc;
}
