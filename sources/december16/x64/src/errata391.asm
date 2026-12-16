bits 64
org DEST
%if WHICH == 0
    mov r8d,eax
    mov rcx,r12
    mov rdx,rdi
    call INFO
    mov rbx,[rsp+0x48]
    jmp 0x36cba7
%else
%error Unknown correction
%endif
