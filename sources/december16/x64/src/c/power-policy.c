/* XP power-policy serialization for the 391.35 firmware interface. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef __UINTPTR_TYPE__ Host;
#define P(p,o) (*(Host *)((u8 *)(p)+(o)))
#define STDCALL
#define B(p,o) (*(u8 *)((u8 *)(p)+(o)))
#define W(p,o) (*(u16 *)((u8 *)(p)+(o)))
#define D(p,o) (*(u32 *)((u8 *)(p)+(o)))
typedef u32 (STDCALL *serialize)(void *,void *,void *);
/* Pinned native391583E24 is called by WORKLOAD_MULTIRAIL constructor583E88.
 * It iterates the native clock group and excludes the PMGR-selected GPC domain.
 * This XP-domain reconstruction matches the saved1050 object/surface mask194;
 * other clock layouts still require producer/iterator qualification. */
static u32 initial_clock_mask(void *clk,u32 *result)
{
 u32 mask=D(clk,0x27c0),selected=D(clk,0x29f8),count=B(clk,0x27d8);
 Host *array=(Host *)P(clk,0x27c8);u32 i,value=0,gpc=0;
 if(!count || count>32 || !array || (count<32 && (mask>>count)) ||
    (selected&~mask) || !selected)return 0x1f;
 for(i=0;i<count;i++)if(selected&(1u<<i)){
  void *o=(void *)array[i];u32 deps,domain;
  if(!o || B(o,0)!=4 || B(o,1)!=i)return 0x1f;
  deps=D(o,0x138);domain=D(o,0x40);
  if(deps&~mask)return 0x1f;
  if(domain==0x10000)gpc++;
  if(domain && domain!=0x10000)value|=(1u<<i)|deps;
 }
 /* Only the mapped separate-GPC-domain layout is accepted. */
 if(gpc!=1 || !value)return 0x1f;
 *result=value;return 0;
}
typedef u8 (STDCALL *is_type)(void *,void *,void *,u32);

static void mask_header(void *out,u32 mask)
{
 u32 n=0,t=mask;while(t){n++;t>>=1;}
 B(out,0)=1; B(out,2)=n; D(out,4)=mask;
}

static u32 validate(void *group,u32 kind)
{
 u32 i,mask=D(group,0),count=B(group,0x18);Host *a=(Host *)P(group,8);
 if(count>32 || (mask && (!count || !a)) || (count<32 && (mask>>count)))return 0x1f;
 for(i=0;i<count;i++)if(mask&(1u<<i)){
  void *obj=(void *)a[i];u32 type;
  if(!obj || !P(obj,0x18))return 0x1f;
  type=B(obj,0);
  if(kind==0){
   if(type!=0 && type!=1 && type!=2 && type!=3 && type!=4 && type!=5 && type!=7 && type!=9 && type!=10 && type!=11)return 0x1f;
   if(D(obj,0x1cc)>3 || D(obj,0x1d0)>255 || (!D(obj,0x1cc)&&D(obj,0x1d0)) || !P(obj,0x1d8))return 0x1f;
   if((type==5 || type==7) && (B(obj,type==5?0x238:0x240)!=0xfb || !P(obj,(type==5?0x238:0x240)+0x48)))return 0x1f;
   if(type==11 && (B(obj,0x245)>1 || B(obj,0x24c)==255))return 0x1f;
  }else if(kind==1 || kind==2){if(type!=0)return 0x1f;}
  else return 0x1f; /* Unknown subgroup remains unsupported. */
 }
 return 0;
}

u32 STDCALL gp108_power_class2(void *gpu,void *power,void *out)
{
 u8 *g=(u8 *)power+0x1a28,*a=(u8 *)power+0x1c40,*z=(u8 *)power+0x1e58;
 u32 mask=D(g,0),excluded=D(power,0x19e8),special=0,i,j,status;
 Host *objects=(Host *)P(g,8);u32 clock_mask;u8 old[80];
 void *clk=(void *)P(gpu,0x1e70);
 if(validate(g,0)||validate(a,1)||validate(z,2))return 0x1f;
 if(!clk || !P(clk,0x27c8) || B(clk,0x27d8)>32 || !B(clk,0x27d8))return 0x1f;
 status=initial_clock_mask(clk,&clock_mask);if(status)return status;
 for(i=0;i<2;i++){
  u32 index=B(power,0x19f8+i);
  if(index<32 && (mask&(1u<<index))){
   void *obj=(void *)objects[index];
   if(((is_type)P(obj,0x1d8))(gpu,power,obj,0xfd))special|=1u<<index;
  }
 }
 mask_header(out,mask&~excluded);
 B(out,8)=B(power,0x19d0); B(out,9)=B(power,0x19d1); B(out,10)=B(power,0x1a24);
 for(i=0;i<7;i++)B(out,11+i)=B(power,0x19f4+i);
 B(out,18)=255;B(out,19)=255; /* new optional header indices absent in XP */
 W(out,20)=W(power,0x1a20);W(out,22)=W(power,0x1a22);
 D(out,24)=D(power,0x19d4)&~excluded;
 D(out,28)=D(power,0x19d4)&~special;
 D(out,32)=D(power,0x19d4)&special;
 D(out,36)=D(power,0x19d8)&~excluded;
 D(out,40)=D(power,0x19dc)&~excluded;
 D(out,44)=D(power,0x19e0)&~excluded;
 D(out,48)=D(power,0x19ec);D(out,52)=D(power,0x19f0);
 D(out,56)=0x1000; /* native GP108 GPC domain identifier, not a clock rate */
 for(i=0;i<32;i++)if((mask&~excluded)&(1u<<i)){
  void *obj=(void *)objects[i];u8 *e=(u8 *)out+64+i*64;
  for(j=0;j<80;j++)old[j]=0;
  status=((serialize)P(obj,0x18))(gpu,obj,old);if(status)return status;
  e[0]=old[0];for(j=1;j<=4;j++)e[j+1]=old[j];for(j=8;j<26;j++)e[j]=old[j];
  /* Exact391 common serializer47449C writes its two-byte filterInfo at1A/1B.
   * Stock XP718EB0 emits the equivalent DWORD fields at1C/20. */
  e[26]=(u8)D(obj,0x1cc);e[27]=(u8)D(obj,0x1d0);
  if(B(obj,0)==0){for(j=0;j<12;j++)e[28+j]=old[36+j];}
  else if(B(obj,0)==1){
   for(j=0;j<12;j++)e[28+j]=old[36+j];
   for(j=0;j<6;j++)e[40+j]=old[48+j];e[46]=old[55];e[47]=old[56];
  }
  else if(B(obj,0)==2){for(j=0;j<12;j++)e[28+j]=old[36+j];W(e,40)=W(old,48);}
  /* Exact paired nested MARCH interface: the native XP serializer runs,
   * including its one-shot DOMGRP flag clear and real failure return.
   * Type5 retains its numeric identity; no later enum name is assumed. */
  else if(B(obj,0)==5){e[28]=old[36];for(j=0;j<6;j++)e[32+j]=old[40+j];}
  else if(B(obj,0)==7){e[28]=old[36];D(e,32)=D(old,40);e[36]=old[44];for(j=0;j<6;j++)e[40+j]=old[48+j];}
  /* GEMINI inherits the common serializer; no derived PMU tail. */
  else if(B(obj,0)==10){}
  else if(B(obj,0)==9){e[28]=old[36];e[29]=old[37];}
  else if(B(obj,0)==3){for(j=0;j<3;j++)e[28+j]=old[36+j];}
  else if(B(obj,0)==4){for(j=0;j<3;j++)e[28+j]=old[36+j];W(e,32)=W(old,40);}
  else{
   for(j=0;j<12;j++)e[28+j]=old[36+j];
   e[40]=B(obj,0x245);e[41]=0;e[42]=old[52];e[43]=old[60];
   W(e,44)=W(old,48);W(e,46)=W(old,50);D(e,48)=clock_mask;
   for(j=0;j<4;j++)e[52+j]=old[61+j];
  }
 }
 for(i=0;i<2;i++){
  u8 *group=i?z:a,*header=(u8 *)out+(i?0xc50:0x840);
  u32 m=D(group,0),stride=i?16:32;Host *array=(Host *)P(group,8);
  mask_header(header,m);
  for(j=0;j<32;j++)if(m&(1u<<j)){
   void *obj=(void *)array[j];
   /*3915A5BA2/4D9E7E: association index1->2, weightWORD2->4.*/
   for(u32 k=0;k<80;k++)old[k]=0;
   status=((serialize)P(obj,0x18))(gpu,obj,old);
   if(status)return status;
   u8*e=header+16+stride*j;
if(!i){e[0]=old[0];e[2]=old[1];e[4]=old[2];e[5]=old[3];}
else{
 /* Native3915A5D56/4DA400: XP event index becomes EVENT0 plus index.
  * sample multiplier2->4, targetWORD4->6; PROPGAIN tail8..D retained. */
 e[0]=old[0];e[1]=0;e[2]=0;e[3]=old[1];e[4]=old[2];e[5]=0;
 W(e,6)=W(old,4);for(u32 k=8;k<14;k++)e[k]=old[k];e[14]=0;e[15]=0;
}
  }
 }
 return 0;
}
