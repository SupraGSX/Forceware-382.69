bits 64
org DEST
late equ $$+LATE-DEST
%macro match 2
    mov r10,[%1+0x1fc8]
    test r10,r10
    jz %2
    lea r11,[rel late]
    cmp [r10+0x370],r11
    jne %2
%endmacro
%macro query 0
    mov rcx,rbx
    mov rdx,rdi
    mov r8d,r12d
    call [rdi+0x358]
%endmacro
%if WHICH == 0
; Compare the deadline observation against a separate, real sequence
; query. Only a completed sequence can change timeout to success.
    sub rsp,40
    mov dword [rsp+32],0
    lea r9,[rsp+32]
    query
    test eax,eax
    jnz .pending
    cmp dword [rsp+32],2
    je .done
.pending:
    mov eax,0x65
.done:
    add rsp,40
    ret
%elif WHICH == 1
    match rbx,.legacy
    mov rcx,rbx
    mov rdx,rdi
    call 0x1db130
    cmp byte [rdi+0x840],0
    je 0x398743
    xor esi,esi
    jmp 0x398722
.legacy:
    cmp byte [rdi+0x840],0
    jmp 0x398720
%elif WHICH == 2
    match rbx,.deadline
    lea r9,[rsp+0x70]
    query
    test eax,eax
    jnz 0x398771
    cmp dword [rsp+0x70],1
    jne 0x398771
.deadline:
    mov rdx,r13
    mov rcx,rbx
    jmp 0x398749
%elif WHICH == 3
    cmp eax,0x65
    jne 0x398754
    match rbx,.timeout
    call FINAL
    test eax,eax
    jnz .timeout
    mov dword [rsp+0x70],2
    jmp 0x398754
.timeout:
    jmp 0x398771
%elif WHICH == 4
    cmp byte [rdi],7
    jne .legacy
    match r12,.legacy
    mov rcx,r12
    xor edx,edx
    call [r12+0x600]
.legacy:
    mov rbx,[rbp+0x9d8]
    jmp 0x3987eb
%elif WHICH == 5
    match r12,.legacy
    jmp 0x39894c
.legacy:
    xor edx,edx
    mov rcx,r12
    jmp 0x398944
%else
%error Unknown wait site
%endif
