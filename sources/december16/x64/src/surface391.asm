bits 64
org DEST
%if WHICH == 0
    lea rax,[rel slots]
    ret
slots equ $$+TABLE-DEST
%elif WHICH == 1
    mov rcx,rsi
    mov rdx,rbx
    mov r8d,edi
    call CLEANUP
    mov rbx,[rsp+0x30]
    mov rsi,[rsp+0x38]
    jmp 0x399aec
%else
%error Unsupported surface method
%endif
