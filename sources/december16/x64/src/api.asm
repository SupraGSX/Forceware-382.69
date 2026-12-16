; Public version on successful results only. AMD64 leaf returns to MOV EBX,EAX.
org DEST
%if WIDE
bits 64
; The native function uses RBX as output pointer until MOV EBX,EAX.
    test eax,eax
    jnz .resume
    cmp dword [rbx+4],36881
    jne .resume
    mov dword [rbx+4],38269
.resume:
    lea rcx,[rsp+0x30]
    ret
%else
bits 32
; WOW64 keeps the pointer in EDI, result in ESI, through cleanup.
    pushfd
    test esi,esi
    jnz .restore
    cmp dword [edi+4],36881
    jne .restore
    mov dword [edi+4],38269
.restore:
    popfd
    mov eax,esi
    mov ecx,[ebp-12]
    jmp 0x87cbe
%endif
