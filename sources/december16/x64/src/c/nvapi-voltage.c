/* P620/1050Ti voltage reporting; verified GT1030 current-voltage query only through real policy-status APIs. No SET/cache fallback. */
typedef unsigned int U;typedef unsigned char B;
#define D(p,o) (*(U*)((B*)(p)+(o)))
#define C __attribute__((cdecl))
#define S __attribute__((stdcall))
typedef int(C*Read)(void*,void*);typedef int(C*Pci)(void*,U*,U*,U*,U*);
typedef void*(S*Alloc)(U,U);typedef void*(S*Free)(void*);
static int eligible(void*g,Pci pci,int allow108){U d=0,s=0,r=0,e=0;return !pci(g,&d,&s,&r,&e)&&((d==0x1cb610de&&e==0x1cb6)||(d==0x1c8210de&&e==0x1c82)||(allow108&&d==0x1d0110de&&e==0x1d01));}
static int read_policy(void*g,B*out,Read info,Read status,Alloc alloc,Free free){
 B*b=alloc(0x40,0x2480);if(!b)return -130;B*t=b+0x1200;D(b,0)=0x1114c;int s=info(g,b);
 if(!s){U i=b[8],mask=D(b,4);if(i>=32||!(mask&(1u<<i)))s=-104;
  else{D(t,0)=0x11248;D(t,4)=mask;s=status(g,t);
   if(!s){B*q=t+0x48+i*0x90;if(D(t,4)!=mask||D(q,0)!=0)s=-104;
    else{D(out,36)=0;D(out,40)=D(q,4);}}
  }
 }free(b);return s;
}
int C gp419_current(void*g,B*out,Read old,Read info,Read status,Pci pci,Alloc alloc,Free free){
 int s=old(g,out);if(s!=-104||!g||!out||D(out,0)!=0x1004c||!eligible(g,pci,1))return s;
 return read_policy(g,out,info,status,alloc,free);
}
int C gp419_legacy(void*g,B*out,Read old,Read info,Read status,Pci pci,Alloc alloc,Free free){
 int s=old(g,out);if(s||!g||!out||D(out,0)!=0x1008c||D(out,8)!=1||D(out,12)||D(out,16)||!eligible(g,pci,0))return s;
 B v[76]={0};D(v,0)=0x1004c;s=read_policy(g,v,info,status,alloc,free);if(!s)D(out,16)=D(v,40);return s;
}
