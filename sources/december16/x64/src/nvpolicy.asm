org DEST
%if WIDE
bits 64
%if WHICH == 0
; Direct native entry with two caller arguments, four NVAPI function
; pointers and two existing LocalAlloc/LocalFree import slots.
    sub rsp,72
    lea r8,[rel old_entry]
    lea r9,[rel info]
    lea rax,[rel live]
    mov [rsp+32],rax
    lea rax,[rel pci]
    mov [rsp+40],rax
    mov rax,[rel allocate]
    mov [rsp+48],rax
    mov rax,[rel free]
    mov [rsp+56],rax
    call POLICY
    add rsp,72
    ret
old_entry equ $$+OLD-DEST
info equ $$+0x140090-DEST
live equ $$+0x140ac0-DEST
pci equ $$+0x10c9a0-DEST
allocate equ $$+0x2cb250-DEST
free equ $$+0x2cb260-DEST
%elif WHICH == 1
; Reproduce the original status store and TEST, then use its native
; cleanup branch for an explicitly empty, successful GP107 result.
    mov [rsp+8+0x68],eax
    test eax,eax
    jnz .return
    cmp word [r12+0x9c5],0x3147
    jne .original
    cmp byte [r12+0x9c7],7
    jne .original
    cmp byte [r12+0x9bd],1
    jne .original
    mov ecx,17
.clear:
    mov dword [rbx+rcx*4],0
    dec ecx
    jnz .clear
    cmp ecx,1
    ret
.original:
    test eax,eax
.return:
    ret
%elif WHICH == 2
    sub rsp,56
    call 0x1baa20
    test al,al
    jnz .done
    mov qword [rsp+32],0x10010
    mov qword [rsp+40],0
    mov rcx,HANDLE
    lea rdx,[rsp+32]
    call 0x115300
    test eax,eax
    jnz .no
    cmp dword [rsp+36],0x130
    jne .no
    mov eax,[rsp+40]
    sub eax,7
    cmp eax,1
    setbe al
    movzx eax,al
    jmp .done
.no:
    xor eax,eax
.done:
    add rsp,56
    ret
%endif
%else
bits 32
%if WHICH == 1
    pushfd
    pushad
    mov eax,[ebp-0x38]
    cmp word [eax+0x9c5],0x3147
    jne .original
    cmp byte [eax+0x9c7],7
    jne .original
    cmp byte [eax+0x9bd],1
    jne .original
    mov edi,[ebp-0x34]
    add edi,4
    xor eax,eax
    mov ecx,17
    cld
    rep stosd
    popad
    popfd
    jmp 0x103402
.original:
    popad
    popfd
    mov ebx,[ebp-0x34]
    cmp byte [ebx+4],0
    jmp 0x102e48
%elif WHICH == 2
    call 0x195e70
    test al,al
    jnz .done
    sub esp,16
    xor eax,eax
    mov dword [esp],0x10010
    mov [esp+4],eax
    mov [esp+8],eax
    mov [esp+12],eax
    mov edx,esp
    push edx
    push dword [ebp+8]
    call 0x102330
    add esp,8
    test eax,eax
    jnz .no
    cmp dword [esp+4],0x130
    jne .no
    mov eax,[esp+8]
    sub eax,7
    cmp eax,1
    setbe al
    movzx eax,al
    jmp .restore
.no:
    xor eax,eax
.restore:
    add esp,16
.done:
    ret
%endif
%endif
