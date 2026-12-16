bits 64
org DEST
%if WHICH == 0
    mov r10,[rcx+0x1fc8]
    test r10,r10
    jz .native
    lea r11,[rel $$+LATE-DEST]
    cmp [r10+0x370],r11
    jne .native
    call TARGET
    jmp 0x2e6fd2
.native:
    call 0x2f6040
    jmp 0x2e6f3d
%elif WHICH == 1
    mov rcx,rsi
    mov rdx,rbx
    call TARGET
    cmp [rbx+0x24578],ebp
    jmp 0x3e660e
%else
; The host restores its own frame before tail calling RAX.
    lea rax,[rel $$+TARGET-DEST]
    jmp 0x3e6a0b
%endif
