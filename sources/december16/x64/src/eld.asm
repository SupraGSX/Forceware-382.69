bits 64
org DEST
    sub rsp,40
    lea rcx,[rsp+48]
    mov rdx,rbx
%if FAILURE
    call FUNC
    mov rdi,[rsp+48+0x48]
%else
    mov r8,r12
    mov r9b,r14b
    call FUNC
    mov rcx,[r15+8]
    lea rax,[rsp+48+0x40]
%endif
    add rsp,40
    ret
