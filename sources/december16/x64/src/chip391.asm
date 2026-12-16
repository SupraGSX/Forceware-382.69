bits 64
org DEST
%if WHICH == 0
; GP108 owns two physical copy engines. Check the current adapter's
; provider before changing the native physical-to-logical engine map.
    cmp dword [rbx+0xcb0],0x130
    jne .native
    cmp dword [rbx+0xcac],8
    jne .native
    mov rax,[rbx+0x1fc8]
    test rax,rax
    jz .native
    lea rdx,[rel getter]
    cmp [rax+0x370],rdx
    jne .native
    mov r9d,0x10402c
    xor r8d,r8d
    xor edx,edx
    mov dword [rsp+0x20],0x77777732
    call [rbx+0x380]
    mov r9d,0x104034
    xor r8d,r8d
    xor edx,edx
    mov rcx,rbx
    mov dword [rsp+0x20],0xb0a
    jmp 0x307974
.native:
    mov r9d,0x104034
    jmp 0x30792f
getter equ $$+LATE-DEST
%elif WHICH == 1
; XP homes the GPU, clock and PLL setup in its caller's three slots.
; R12D is the reference frequency, ESI the integer, R11D the error.
    mov rcx,[rsp+0x130]
    mov rdx,[rsp+0x138]
    mov r8,[rsp+0x140]
    mov r9d,esi
    shl r11,32
    or r9,r11
    call SDM
    mov esi,eax
    shr rax,32
    mov r11d,eax
    mov [rsp+0x40],r11d
    mov r8d,esi
    shl r8d,13
    mov r9d,r12d
    mov r10d,[rsp+0x80]
    xor edx,edx
    jmp 0x2f5b11
%else
%error Unsupported chip routine
%endif
