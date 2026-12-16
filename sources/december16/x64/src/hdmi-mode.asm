bits 64
org DEST
%if WHICH == 0
; A recognized HDMI output keeps its native HDMI path even above
; 165 MHz. Other modes take the original DVI link-count decision.
    sub rsp,72
    mov [rsp+32],rcx
    mov [rsp+40],rdx
    mov [rsp+48],r8
    mov [rsp+56],eax
    mov rcx,rdi
    mov edx,r8d
    call 0x4e860
    mov r9d,eax
    and r9d,3
    mov rcx,[rsp+32]
    mov rdx,[rsp+40]
    mov r8,[rsp+48]
    mov eax,[rsp+56]
    add rsp,72
    cmp r9d,3
    je .done
    cmp dword [rbp+0x18],165000
.done:
    ret
%elif WHICH == 1
; RBX = PDEV and R12 = selected physical mode. The native AMD64 RM
; wrapper takes (driver, client, object, method, packet, length).
    sub rsp,72
    mov ecx,[rbx+0x114]
    mov [rsp+48],ecx
    mov ecx,[r12]
    mov [rsp+52],ecx
    mov [rsp+56],edx
    lea rax,[rsp+48]
    mov [rsp+32],rax
    mov dword [rsp+40],12
    mov rcx,[rbx+8]
    mov edx,[rbx+0x90]
    mov r8d,[rbx+0xb8]
    mov r9d,0x730293
    call 0x3e860
    test eax,eax
    jnz .failed
    cmp dword [rsp+56],1
    sete al
    movzx eax,al
    jmp .done
.failed:
    xor eax,eax
.done:
    add rsp,72
    ret
%elif WHICH == 2
; Set the latch in the unused home slot for argument four.
    mov [rsp+8+0x70],r15d
    mov byte [rsp+8+0x668],0
    ret
%elif WHICH == 3
    test r12,r12
    jz .native
    cmp dword [r12+0x34],34000
    jbe .native
    mov rcx,rbx
    mov edx,[r12]
    call 0x4e860
    and eax,3
    cmp eax,3
    jne .native
    mov edx,0xd8434401
    call CONTROL
    test eax,eax
    jz 0x5160f
    mov byte [rsp+0x668],1
.native:
    test byte [rbx+0x12c],0xf0
    jmp 0x50f8f
%elif WHICH == 4
; Keep the PDEV pointer in RBX until END has consumed the native result.
    cmp byte [rsp+0x668],0
    je .done
    mov byte [rsp+0x668],0
    mov r14b,al
    mov edx,0xd8434402
    call CONTROL
    and al,r14b
.done:
    mov bl,al
    test r12,r12
    jz 0x5161f
    mov rcx,r12
    jmp 0x51619
%elif WHICH == 5
; The caller has another boolean at +1E8, widened to a DWORD by the
; compiler. Keep that value distinct from the aggregate success flag.
    mov [rsp+8+0x1e8],bpl
    mov byte [rsp+8+0x1ef],1
    ret
%elif WHICH == 6
    test eax,eax
    jnz .next
    mov byte [rsp+8+0x1ef],0
.next:
    inc r12d
    add rbp,4
    ret
%elif WHICH == 7
    mov dil,[rsp+8+0x1ef]
    mov rsi,[rsp+8+0x1c0]
    ret
%else
%error Unknown HDMI display path
%endif
