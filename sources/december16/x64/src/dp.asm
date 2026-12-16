bits 64
org DEST
%if WHICH == 0
; Intercept the existing four-parameter DPCD parser. RDI and R12D are
; the same adapter and output mask supplied to the preceding native read.
    sub rsp,56
    mov [rsp+32],rdi
    mov [rsp+40],r12d
    call CAPS
    add rsp,56
    ret
%elif WHICH == 1
; The default order is consumed low nibble first. Registry overrides stay
; in the native path. Use the final 11-9 GP107 order, not the October order.
    mov dword [rsp+8+0x4f8],0x65432178
    cmp dword [rbx+0xcf8],0x130
    jne .done
    cmp dword [rbx+0xcfc],7
    jne .done
    mov dword [rsp+8+0x4f8],0x65432187
.done:
    ret
%elif WHICH == 2
; Clamp only the admission calculation. Successful training updates the
; bitmap and ceiling through the original code, including its zero default.
    cmp r8d,24
    jbe .ready
    mov r8d,24
.ready:
    lea r10,[rel tried]
    ret
tried equ $$+PAIRS-DEST
%elif WHICH == 3
    mov eax,24
    cmp ecx,eax
    cmova ecx,eax
    test ecx,ecx
    ret
%elif WHICH == 4
    cmp r8d,10
    je .done
    cmp r8d,20
    je .done
    cmp r8d,30
    cmovne r12d,edi
.done:
    ret
%elif WHICH == 5
; A non-DP record also reaches this copy. Do not leak the request marker.
    cmp dword [rbx+0x2c],0x44505031
    jne .done
    mov dword [rbx+0x2c],0
.done:
    mov rax,[rbx]
    mov [r14],rax
    ret
%else
%error Unknown DP adaptation
%endif
