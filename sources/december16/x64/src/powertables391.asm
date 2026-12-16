bits 64
org DEST
    mov r10,[rcx+0x1fc8]
    test r10,r10
    jz .native
    lea r11,[rel $$+LATE-DEST]
    cmp [r10+0x370],r11
    jne .native
    cmp r8b,1
    je TARGET
    cmp r8b,2
    je TARGET
    cmp r8b,4
    je TARGET
    cmp r8b,5
    je TARGET
    cmp r8b,6
    jne .native
    cmp r9w,24
    jne .native
    cmp word [rsp+0x28],0
    je TARGET
.native:
    mov r11,rsp
    mov [r11+0x10],rbx
    jmp 0x388d57
