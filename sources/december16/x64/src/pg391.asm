bits 64
org DEST
%if WHICH == 0
    jmp 0xa5940
%elif WHICH == 1
    mov r8,rdi
    jmp FACTORY
%elif WHICH == 2
    call UPDATE
    test eax,eax
    jnz .failed
    mov rdx,rbx
    test rdx,rdx
    jz 0x391f83
    jmp 0x391f6c
.failed:
    mov ebp,eax
    mov r14,[rsp+0xa0]
    mov r13,[rsp+0x90]
    jmp 0x3921f8
%elif WHICH == 3
    mov rcx,rbx
    mov rdx,rbp
    mov r8d,edi
    mov r9d,[rsp+0x30]
    call ROW
    mov byte [rbx-4],1
    mov dword [rbx],0x3fff
    jmp 0x4b3837
%elif WHICH == 4
; Successful parse and early error share this epilogue. The native
; error jump lands here with a nonzero result and must bypass the reset.
    test eax,eax
    jnz .resume
    mov rcx,rbx
    mov rdx,rbp
    mov r8d,edi
    call PARSED
    xor eax,eax
.resume:
    mov r12,[rsp+0x90]
    jmp 0x4b3898
%elif WHICH == 5
    mov rcx,rsi
    mov rdx,rdi
    movzx r8d,byte [rsp+0xc0]
    call FILTER
    movzx r8d,byte [rsp+0xc0]
    jmp 0x3924c1
%elif WHICH == 6
; r14b is replaced by zero at the end of this branch, then r14 is
; restored from the native save area. Use it for the index across calls.
    movzx r14d,al
    mov rcx,rsi
    mov rdx,rbx
    mov r8d,r14d
    lea r9,[rsp+0x98]
    call WORD_FN
    mov r11d,r14d
    mov rcx,r11
    jmp 0x392076
%elif WHICH == 7
    mov r12d,eax
    mov rcx,r15
    mov rdx,r13
    call READY_FN
    test eax,eax
    jz .native
    mov byte [rsp+0x90],0
.native:
    mov rdx,[rsp+0x98]
    lea r9,[rsp+0x90]
    mov rcx,[rdx+0x4f8]
    jmp 0x204ac6
%elif WHICH == 8
    mov rcx,r15
    mov rdx,r13
    movzx r8d,byte [rsp+0x90]
    call LATENCY
    movzx r9d,byte [rsp+0x20]
    test eax,eax
    jz .unhandled
    mov r9d,0x101
    cmovns ebx,eax
.unhandled:
    mov rax,[rsp+0x28]
    jmp 0x204b54
%elif WHICH == 9
    test r9d,0x100
    jz .native
    add rdx,100
    jmp .sum
.native:
    add edx,100
.sum:
    add ecx,r12d
    jmp 0x204b93
%else
%error bad PG hook
%endif
