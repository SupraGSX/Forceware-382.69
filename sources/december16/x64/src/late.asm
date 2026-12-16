bits 64
org DEST
; Register after native GP106 succeeds. Both extended tables are immutable,
; rebased by the loader and valid for the lifetime of this image.
%if WHICH == 0
    sub rsp,40
    call 0xdbd80
    test eax,eax
    jnz .done
    mov ecx,0x3b
    lea rdx,[rel table7]
    call 0x107db0
    test eax,eax
    jnz .done
    mov ecx,0x3c
    lea rdx,[rel table8]
    call 0x107db0
.done:
    add rsp,40
    ret
table7 equ $$+FIRST-DEST
table8 equ $$+SECOND-DEST
%elif WHICH == 1
; Run the original AMD64 object constructor first. The replacement entries
; are pairs of byte offsets and image-relative function addresses.
    sub rsp,40
    mov [rsp+48],rcx
    mov [rsp+56],rdx
    call ORIG
    mov rcx,[rsp+48]
    test rcx,rcx
    jz .done
%if EARLY
    ; The GPU constructor can run before the native identity cache is
    ; populated. Only the registered GPU table may install these methods.
    mov r8d,[rcx+0xcb0]
    or r8d,[rcx+0xcac]
    jz .install
%endif
    cmp dword [rcx+0xcb0],0x130
    jne .done
    cmp dword [rcx+0xcac],DIE
    jne .done
.install:
    lea r8,[rel image]
    lea r9,[rel entries]
    mov rdx,[rsp+56]
    mov ecx,COUNT
.next:
    mov r10d,[r9]
    mov r11d,[r9+4]
    add r11,r8
    mov [rdx+r10],r11
    add r9,8
    dec ecx
    jnz .next
.done:
    add rsp,40
    ret
image equ $$-DEST
entries equ $$+DATA-DEST
%elif WHICH == 2
; GP107/108 GPU selector. The native method returns zero out of range.
    sub edx,0x11
    xor eax,eax
    cmp edx,11
    ja .done
    lea rcx,[rel classbytes]
    movzx eax,byte [rcx+rdx]
.done:
    ret
classbytes equ $$+DATA-DEST
%elif WHICH == 3 || WHICH == 4
; Optional DWORD outputs. RCX and RDX are the owner and GR object.
    test r8,r8
    jz .second
    mov dword [r8],VALUE1
.second:
    test r9,r9
    jz .third
    mov dword [r9],VALUE2
.third:
%if WHICH == 4
    mov r10,[rsp+40]
    test r10,r10
    jz .done
    mov dword [r10],0x300
.done:
%endif
    xor eax,eax
    ret
%elif WHICH == 5
; Same query ABI and output structure as the native XP x64 GR method.
    sub rsp,40
    mov rax,rdx
    mov edx,0x17
    mov rcx,[rax+0xc00]
    call [rax+0x2a8]
    mov dword [rax+0x154],0xe94
    mov dword [rax+0x158],0xe94
    mov dword [rax+0x15c],0x4a0
    mov dword [rax+0x160],0x100
    mov dword [rax+0x170],0x200
    mov dword [rax+0x174],0x200
    xor eax,eax
    add rsp,40
    ret
%elif WHICH == 6
; Preserve native feature initialization. Disable the GP104-only bit.
    sub rsp,40
    mov [rsp+48],rdx
    call 0xcc060
    mov rdx,[rsp+48]
    mov byte [rdx+0xbe5],0
    add rsp,40
    ret
%elif WHICH == 7
    lea rax,[rel gates]
    ret
gates equ $$+DATA-DEST
%else
%error unknown mode
%endif
