bits 64
org DEST
; The seventh parameter follows six native parameters and 58h of saved state.
%define limit dword [rsp+0x90]
%if WHICH == 0
    mov eax,limit
    cmp dword [r8+0x2a],eax
%elif WHICH == 1
    mov eax,[rcx+r10+0x30]
    xor edx,edx
    div limit
    mov ecx,eax
    mov eax,r8d
    xor edx,edx
    div limit
    cmp ecx,eax
%elif WHICH == 2
    cmp r8d,limit
%else
%error Bad fragment
%endif
    jmp RETURN
