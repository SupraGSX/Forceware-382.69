bits 64
org DEST
    mov r10,[rcx+0x1fc8]
    test r10,r10
    jz .native
    lea r11,[rel $$+LATE-DEST]
    cmp [r10+0x370],r11
    jne .native
    cmp byte [rcx+0x965],0
    je TARGET
.native:
    mov rax,rsp
    mov [rax+0x10],rbx
    jmp 0x3888f7
