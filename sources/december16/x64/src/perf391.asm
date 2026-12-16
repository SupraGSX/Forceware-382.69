bits 64
org DEST
provider equ $$+LATE-DEST
    mov r10,[rcx+0x1fc8]
    test r10,r10
    jz .native
    lea r11,[rel provider]
    cmp [r10+0x370],r11
    jne .native
    mov r8d,KIND
    call TARGET
    jmp FINISH
.native:
    cmp byte [rdx+0x80c8],0
    jmp RESUME
