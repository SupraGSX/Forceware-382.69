bits 64
org DEST
owner equ $$+OWNER-DEST
; Both sites use the per-device secure firmware method, never a global chip flag.
%if WHICH == 0
; R15 GPU, DL BIOS flags, caller RSP+130h points to policy input. The call
; pushes a return address. Preserve BIOS bits and replay the native load.
    mov r9,[r15+0x1fc8]
    test r9,r9
    jz .resume
    mov r9,[r9+0x370]
    cmp r9,[rel owner]
    jne .resume
    mov r9d,edx
    shr r9b,7
    mov [rsp+8+0x130+0x245],r9b
.resume:
    mov r9,[r15+0x1eb8]
    ret
%elif WHICH == 1
; RBP GPU, RDI source, RBX native policy object. The base object is 258h
; bytes. Preserve RCX for the immediately following clock-mask query.
    mov rax,[rbp+0x1fc8]
    test rax,rax
    jz .resume
    mov rax,[rax+0x370]
    cmp rax,[rel owner]
    jne .resume
    mov al,[rdi+0x245]
    mov [rbx+0x245],al
.resume:
    movzx eax,byte [rdi+0x244]
    ret
%else
%error Unknown PMGR routine
%endif
