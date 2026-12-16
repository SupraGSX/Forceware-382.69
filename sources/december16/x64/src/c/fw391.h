/* Common XP AMD64 resource-manager fields, derived from native constructors. */
#ifndef FW391_H
#define FW391_H
typedef unsigned char B;
typedef unsigned short H;
typedef unsigned int U;
typedef unsigned long long A;
#define D(p,k) (*(U *)((B*)(p)+(k)))
#define W(p,k) (*(H *)((B*)(p)+(k)))
#define P(p,k) (*(B **)((B*)(p)+(k)))
#define Q(p,k) (*(A *)((B*)(p)+(k)))
extern B *late_ucode(void);
static inline int late(B*g) {
    B*s;
    return g && (s=P(g,0x1fc8)) && P(s,0x370)==(B*)late_ucode;
}
#endif
