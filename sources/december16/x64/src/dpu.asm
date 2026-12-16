bits 64
org DEST
late equ $$+LATE-DEST
%macro provider 2
    mov r10,[%1+0x1fc8]
    test r10,r10
    jz %2
    lea r11,[rel late]
    cmp [r10+0x370],r11
    jne %2
%endmacro
%macro metadata 2
    mov r10,[%1+0x1c0]
    test r10,r10
    jz %2
    mov r10,[r10+0xf0]
    test r10,r10
    jz %2
    mov r10,[r10+0x370]
    test r10,r10
    jz %2
    cmp dword [r10+12],0x01698d1a
    jne %2
%endmacro
%if WHICH == 0
    provider rsi,.original
    test dil,0x40
    jz 0x298ad0
    bts ebx,6
    jmp .read
.original:
    test dil,dil
    jns 0x298ad0
    bts ebx,7
.read:
    mov r9d,0x627094
    xor r8d,r8d
    xor edx,edx
    mov rcx,rsi
    jmp 0x298a9e
%elif WHICH == 1
    mov dword [rsp+0x20],0x90
    provider rsi,.done
    mov dword [rsp+0x20],0x50
.done:
    jmp 0x33f031
%elif WHICH == 2
    mov r8,[rsi+0x28]
    provider rbp,.done
    cmp dword [rbx+0x4d0],1
    jne .done
    cmp dword [rbx+0x3f0],0x627000
    jne .done
    mov r10,[rbx+0x370]
    test r10,r10
    jz .done
    cmp dword [r10+12],0x01698d1a
    jne .done
    mov dword [r8+0x150+0x94],0
.done:
    lea r9,[rsp+0x48]
    jmp 0x440071
%elif WHICH == 3
    mov edx,eax
    mov rcx,rdi
    call ROUTING
    mov ebx,eax
    test r15,r15
    jmp 0x2991b7
%elif WHICH == 4
    mov eax,[rbx+0x184c]
    mov [rsp+0x80],eax
    provider r12,.done
    metadata r13,.done
    cmp word [rsp+0x68],0x1c03
    jne .done
    cmp byte [rsp+0x6c],0
    jne .done
    cmp byte [rsp+0x6d],1
    ja .done
    mov [rsp+0x7c],eax
    mov byte [rsp+0x69],0x18
.done:
    jmp 0x29980d
%elif WHICH == 5
    mov r8d,0xcb8
    provider rdi,.done
    metadata rbp,.done
    mov r8d,0x1cb8
.done:
    jmp 0x298fd2
%elif WHICH == 6
    mov r9,rcx
    mov r8,rdi
    mov rdx,rbx
    mov rcx,rbp
    call CURRENT
    mov [rdi+0x1020],rax
    jmp 0x341bc0
%elif WHICH == 7
    mov r9,rdx
    mov r8,rbx
    mov rdx,rdi
    mov rcx,rbp
    call INLINE
    jmp 0x29937e
%elif WHICH == 8
    mov r9,rdx
    mov r8,rbx
    mov rdx,rdi
    mov rcx,rbp
    call HANDOFF
    mov r11,rax
    jmp 0x2993a7
%else
%error Unsupported DPU site
%endif
