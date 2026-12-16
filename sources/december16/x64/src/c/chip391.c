#include "fw391.h"
/* Non-DFS solver. The fractional error is signed even when the integer
 * multiplier uses the full unsigned range. The pair travels in RAX. */
typedef U (*Attribute)(B*,U,U);
A sdm391(B*g,B*c,B*p,A pair){
    if(!g||D(g,0xcb0)!=0x130||D(g,0xcac)!=7||!c||P(g,0x1e70)!=c||
       !p||(D(p,0x1c)&0x8000)||!P(c,0x1e0))return pair;
    Attribute read=(Attribute)P(c,0x1e0);
    U which=D(p,0),vco=D(p,0x34),n=(U)pair;
    U lo=read(c,which,12+vco),hi=read(c,which,14+vco);
    int fraction=(int)(pair>>32);
    while(fraction>4096&&n<hi){n++;fraction-=8192;}
    while(fraction< -4096&&n>lo){n--;fraction+=8192;}
    return ((A)(U)fraction<<32)|n;
}
