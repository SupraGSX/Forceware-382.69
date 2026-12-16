bits 64
org DEST
; Successful fuse read. Validation of the two returned words follows in
; the original XP routine. Retain the stock ID 10 exception elsewhere.
    mov r10,[r12+0x1fc8]
    test r10,r10
    jz .stock
    lea r11,[rel $$+LATE-DEST]
    cmp [r10+0x370],r11
    je 0x3f2d9f
.stock:
    cmp byte [rdi+0x40],10
    jne 0x3f2d9f
    jmp 0x3f2d87
