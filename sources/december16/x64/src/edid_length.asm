bits 64
org DEST
; The existing operation already caps its copy at 256 bytes. Keep the
; requested length in a nonvolatile register across the native copy.
    mov r12d,[rsp+0x28]
    call 0x387f0
    mov edx,r12d
    mov r12d,[rsp+0xf8]
    test eax,eax
    jnz 0x19f148
    mov eax,[rsp+0x40]
    cmp eax,0x10
    jb .done
    cmp eax,0x14
    jbe .v1
    cmp eax,0x20
    jne .done
    jmp .want_two
.v1:
    cmp eax,0x13
    jb .want_one
    cmp edx,256
    jb .want_one
    cmp byte [rdi+0x7e],0
    je .want_one
.want_two:
    cmp edx,256
    jb .want_one
    mov edx,256
    jmp .store
.want_one:
    mov ecx,128
    cmp edx,ecx
    cmova edx,ecx
.store:
    mov [rsp+0xf0],edx
.done:
    jmp 0x19e4b0
