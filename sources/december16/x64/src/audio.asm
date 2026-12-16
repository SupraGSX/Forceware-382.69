bits 64
org DEST
%if WHICH == 0
; Directly enter the six-argument C handler only for the discovery query.
    cmp edx,0x782e
    jne .native
    cmp r8d,8
    jne .native
    test r9,r9
    jz .native
    cmp dword [r9],0x11
    je GATE
.native:
    mov [rsp+8],rbx
    jmp 0x1c075
%elif WHICH == 1 || WHICH == 2
    mov r9,r8
    mov r8d,edx
    mov rdx,rcx
%if WHICH == 1
    mov rcx,rsi
    jmp PARSED
%else
    mov rcx,r15
    jmp SUMMARY
%endif
%elif WHICH == 3
    sub rsp,40
    mov rcx,rsi
    mov rdx,r15
    call SINK
    add rsp,40
    test eax,eax
    ret
%elif WHICH == 4
; RBX native summary, RDI CTA base, R8 payload, R10 collection end.
; Keep legacy HDMI identity in preference to Forum and unrelated blocks.
    and eax,31
    lea rcx,[r8+rax]
    sub rcx,rdi
    cmp rcx,127
    ja .skip
    cmp rcx,r10
    ja .skip
    cmp eax,3
    jb .skip
    cmp word [r8],0x0c03
    jne .other
    cmp byte [r8+2],0
    jne .other
    cmp eax,5
    jb .skip
    mov ecx,31
.clear:
    dec ecx
    mov byte [rbx+rcx+0x45],0
    jnz .clear
    jmp .copy
.other:
    cmp word [rbx+0x45],0x0c03
    jne .forum
    cmp byte [rbx+0x47],0
    je .skip
.forum:
    cmp word [r8],0x5dd8
    jne .copy
    cmp byte [r8+2],0xc4
    je .skip
.copy:
    xor ecx,ecx
.more:
    mov dl,[r8+rcx]
    mov [rbx+rcx+0x45],dl
    inc ecx
    cmp ecx,eax
    jb .more
.skip:
    add r8,rax
    jmp 0x50ee14
%else
%error Unknown audio method
%endif
