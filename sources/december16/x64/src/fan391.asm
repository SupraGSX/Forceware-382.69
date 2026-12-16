bits 64
org DEST
    mov r10,[rcx+0x1fc8]
    test r10,r10
    jz .stock
    lea r11,[rel $$+LATE-DEST]
    cmp [r10+0x370],r11
%if WHICH == 0
    jne .stock
    call TARGET
    jmp 0x3ee78a
.stock:
    mov r11,[rcx+0x1ef0]
    jmp 0x3ee69e
%else
    je TARGET
.stock:
%if WHICH == 1
    mov rax,rsp
    mov [rax+0x10],rbx
    jmp 0x3eeab7
%else
    mov [rsp+0x10],rbx
    jmp RESUME
%endif
%endif
