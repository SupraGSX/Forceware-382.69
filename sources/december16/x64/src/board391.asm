bits 64
org DEST
provider equ $$+LATE-DEST
%if WHICH == 0
; The 1803e0 prologue has saved the nonvolatiles and established its
; fixed frame. Preserve R11 (original RSP) on the stock continuation.
    mov r10,[rcx+0x1fc8]
    test r10,r10
    jz .native
    lea rax,[rel provider]
    cmp [r10+0x370],rax
    jne .native
    call TARGET
    jmp 0x1805a7
.native:
    xor eax,eax
    mov rbp,rdx
    jmp 0x1803fc
%else
; Each site immediately calls the native descriptor constructor.
    mov r10,[rcx+0x1fc8]
    test r10,r10
    jz .native
    lea r11,[rel provider]
    cmp [r10+0x370],r11
    jne .native
    mov byte [rbx+OFFSET],14
    jmp RESUME
.native:
    mov byte [rbx+OFFSET],29
    jmp RESUME
%endif
