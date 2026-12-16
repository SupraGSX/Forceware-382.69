bits 64
org DEST
%macro late_chip 1
    test rcx,rcx
    jz %1
    cmp dword [rcx+0xcb0],0x130
    jne %1
    mov r10d,[rcx+0xcac]
    sub r10d,7
    cmp r10d,1
    ja %1
    mov r10,[rcx+0x1fc8]
    test r10,r10
    jz %1
    lea r11,[rel owner]
    cmp [r10+0x370],r11
    jne %1
%endmacro
%if WHICH == 0
; Emit the longer delay only when the original generator requests one.
    mov r8d,300
    late_chip .ready
    mov r8d,500
.ready:
    jmp 0x2742e6
owner equ $$+LATE-DEST
%elif WHICH == 1
; XP's public row stores a domain bit at RBX-4 and its type at RBX+4.
    mov [rsp+0xa0],ecx
    mov rcx,r14
    mov rdx,rdi
    mov r8d,[rsp+0xb0]
    lea r9,[rbx-4]
    call PUBLIC
    test eax,eax
    jnz 0x158b12
    mov ecx,[rsp+0xa0]
    inc ecx
    add rbx,0x2c
    jmp 0x158af8
%elif WHICH == 2 || WHICH == 3
; Query ABI is GPU, PERF, P-state, index, output, effective.
%if WHICH == 2
    cmp byte [rsp+0x30],0
    je .native
%else
    lea r11,[rel query]
    cmp [r13+0x898],r11
    jne .native
%endif
    late_chip .native
    cmp r9d,32
    jae .native
    mov r10,[rcx+0x1e70]
    test r10,r10
    jz .native
    mov r10,[r10+0x27c8]
    test r10,r10
    jz .native
    mov r11d,r9d
    mov r10,[r10+r11*8]
    test r10,r10
    jz .native
    cmp byte [r10],4
    jne .native
    cmp byte [r10+0x48],17
    jne .native
    cmp dword [r10+0xd8],0
    je .native
%if WHICH == 3
    mov byte [rsp+0x30],1
%endif
    jmp EFFECTIVE
.native:
%if WHICH == 2
    push rbx
    push rbp
    push rsi
    push rdi
    jmp 0x3d1205
%else
    jmp [r13+0x898]
query equ $$+0x3d1200-DEST
%endif
owner equ $$+LATE-DEST
%elif WHICH == 4
; Preserve callbacks supplied by other domain classes.
    mov rax,[rdx+FIELD]
    lea r10,[rel stock]
    cmp rax,r10
    je COPY
    jmp rax
stock equ $$+PARENT-DEST
%else
%error Unknown clock path
%endif
