bits 64
org DEST
%if WHICH == 0
    push rbx
    push rbp
    push rsi
    push rdi
    push r12
    sub rsp,32
    mov ebx,ecx
    mov rbp,r8
    mov rsi,r9
    mov r12,rdx
    mov rax,[rel profiles]
    mov rcx,[rax+rbx*8]
    test rcx,rcx
    jz .empty
    bt dword [rcx+0x3f3f8],30
    jnc .empty
    mov ecx,1
    mov edx,0x1370
    mov r8d,0x2020564e
    call [rel allocate]
    test rax,rax
    jz .empty
    mov rdi,rax
    jmp short .body
.empty:
    xor eax,eax
    add rsp,32
    pop r12
    pop rdi
    pop rsi
    pop rbp
    pop rbx
    ret
.body:
profiles equ $$+0x97a960-DEST
allocate equ $$+0x85b4b0-DEST
%else
    movzx ebx,al
    mov rcx,rdi
    call [rel free]
    mov eax,ebx
    add rsp,32
    pop r12
    pop rdi
    pop rsi
    pop rbp
    pop rbx
    ret
free equ $$+0x85b4a0-DEST
%endif
