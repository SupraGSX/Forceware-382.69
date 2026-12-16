bits 64
org DEST
provider equ $$+LATE-DEST
%if WHICH == 0
; WPR configuration selected at the native resource-manager dispatch.
    mov dword [rsp+0x2c],15
    lea r11,[rel provider]
    cmp [r10+0x370],r11
    jne .done
    mov dword [rsp+0x2c],12
.done:
    jmp 0x37e83a
%elif WHICH == 1
; A canceled sequence no longer owns its callback. The payload still has
; to pass through both XP cleanup checks for the input and output spans.
    cmp dword [rbx+rdi+12],3
    jne .native
    cmp dword [r12+0xcb0],0x130
    jne .native
    mov eax,[r12+0xcac]
    sub eax,7
    cmp eax,1
    ja .native
    cmp [r12+0x1ef0],rsi
    jne .native
    mov r10,[r12+0x1fc8]
    test r10,r10
    jz .native
    lea r11,[rel provider]
    cmp [r10+0x370],r11
    je 0x3962f9
.native:
    mov rax,[rbx+rdi+0x68]
    mov dword [rbx+rdi+0xc],3
    jmp 0x3962db
%else
%error Unknown lifecycle adapter
%endif
