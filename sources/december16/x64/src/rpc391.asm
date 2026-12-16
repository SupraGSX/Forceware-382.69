bits 64
org DEST
%if WHICH == 0
    lea rax,[rel statuses]
    ret
statuses equ $$+TABLE-DEST
%elif WHICH == 1
    mov [rsp+0x28],rdi
    call RESERVE
    jmp 0x398242
%elif WHICH == 2
    mov [rsp+0x20],r13
    call QUEUE
    jmp 0x3984e9
%else
%error Unrecognized RPC adapter
%endif
