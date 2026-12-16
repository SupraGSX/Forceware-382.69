bits 64
org DEST
    test rcx,rcx
    jz .stock
    mov r10,[rcx+0x1fc8]
    test r10,r10
    jz .stock
    lea r11,[rel $$+LATE-DEST]
    cmp [r10+0x370],r11
    je TARGET
.stock:
    mov r11,rsp
    mov [r11+8],rbx
    jmp 0x3a3c47
