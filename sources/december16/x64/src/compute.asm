; AMD64 continuation of the native Pascal capability switch.
bits 64
org DEST
    sub rcx,0x130
    cmp rcx,8
    je .gp108
    test rcx,rcx
    jmp ENTRY+0xc9
.gp108:
    lea rax,[rel secondary]
    mov dword [rbx+0xcc0],1
    mov dword [rbx+0xd04],3
    mov dword [rbx+0xea4],1
    mov [rbx+0xfd0],r8
    mov [rbx+0xfd8],rax
    jmp ENTRY+0x192
secondary equ $$ + SECOND - DEST
