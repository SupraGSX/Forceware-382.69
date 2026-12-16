bits 64
org DEST
%if WHICH == 0
    jmp qword [rel ioctl]
ioctl equ $$+0x85b490-DEST
%elif WHICH == 1
    cmp esi,10
    je .done
    cmp esi,20
    je .done
    cmp esi,30
    cmovne esi,eax
.done:
    ret
%elif WHICH == 2
; This code runs inside the native mode frame. The saved clock array at +58h
; and depth at EDI precede the native link selection. Reject before its
; fallback branch if the requested clock cannot be transmitted.
    mov rax,[rsp+0x58]
    test rax,rax
    jz 0x5160f
    mov ecx,[rax]
    mov edx,r8d
    mov r8d,[rsp+0x1c0]
    mov r9d,edi
    call CHOOSE
    test eax,eax
    jz 0x5160f
    mov edi,eax
    mov r8d,[rsp+0x1bc]
    mov eax,[rbx+0x650]
    jmp 0x50a56
%elif WHICH == 3
; ESI was reused for a flag in the native selection setup. At this error
; exit the XP cleanup expects the original allocation pointer in RSI.
    test eax,eax
    jnz .ok
    mov rsi,[rsp+0x58]
    jmp 0x5160f
.ok:
    mov r9d,[rsp+0x8c]
    jmp 0x50ac1
%elif WHICH == 4
; Alternate void path, no automatic substitution on insufficient capacity.
; Release the optional saved state and rejoin the original early return,
; including this split frame's RBP restore.
    test eax,eax
    jnz .ok
    mov edx,[rbx+rsi*4+0x8ac]
    mov rcx,rbx
    call 0x4dcf0
    test eax,eax
    jz .exit
    test r12,r12
    jz .exit
    mov rcx,r12
    call qword [rel release]
.exit:
    mov rbp,[rsp+0x630]
    jmp 0x52897
.ok:
    mov r9d,[rsp+0x9c]
    jmp 0x522f8
release equ $$+0x85b4a0-DEST
%else
%error Unknown mode adapter
%endif
