bits 64
org DEST
%if WHICH == 0 || WHICH == 1
    lea rax,[rel address]
    ret
address equ $$+DATA-DEST
%elif WHICH == 2
; Discovery updates the two objects before it tests the partner pointer.
; R12D is the native discovery state. Preserve RAX for the following MOV.
    mov [rsi+0x1670],r12d
    mov qword [rsi+0x1ef0],0
    mov qword [rsi+0x1ef8],0
    test rax,rax
    jz .out
    mov qword [rax+0x1ef0],0
    mov qword [rax+0x1ef8],0
.out:
    ret
%elif WHICH == 3 || WHICH == 4
; Native SOR depth budget has separate direct, doubled and divided paths.
    sub rsp,40
    mov rcx,r12
    mov rdx,rbp
    call FUNC
%if WHICH == 3
    mov edi,eax
%endif
    add rsp,40
    ret
%elif WHICH == 5 || WHICH == 6
    sub rsp,40
    mov rcx,[rsp+48+0x190]
    mov rdx,rdi
    call FUNC
%if WHICH == 5
    mov rcx,rdi
    mov dword [rsp+48+0x70],3
%else
    and dword [rdi+0x20],0xfffffffb
    mov esi,[rsp+48+0x44]
%endif
    add rsp,40
    ret
%elif WHICH == 7
; Continue in the existing RM frame (its original shadow space is available).
    cmp dword [rsi+8],0xd8434401
    je .paired
    cmp dword [rsi+8],0xd8434402
    je .paired
    test byte [rsi+8],1
    jz 0x40a362
    jmp 0x40a34f
.paired:
    mov rcx,[rsp+0x70]
    mov rdx,r12
    mov r8d,[rsi+8]
    call FUNC
    mov [rsi+8],eax
    xor edi,edi
    jmp 0x40a42b
%elif WHICH == 8
    sub rsp,40
    mov rcx,[rsp+48+0x70]
    mov rdx,r12
    mov r8,rbx
    mov r9d,[rsi+8]
    call FUNC
    mov edx,[rsi+4]
    lea r8,[rsp+48+0x60]
    add rsp,40
    ret
%elif WHICH == 9
    mov rcx,rdi
    mov rdx,[rsp+0x90]
    mov r8,r13
    movzx r9d,bpl
    call FUNC
    jmp 0x32e4c2
%else
%error Unknown HDMI path
%endif
