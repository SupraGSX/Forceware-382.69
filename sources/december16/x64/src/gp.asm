bits 64
org DEST
; XP x64. Image references are RIP relative. Host pointers are always 64 bits.
%macro admit 3
    cmp dword [%1+0xcb0],0x130
    jne %3
    mov %2,[%1+0xcac]
    cmp %2,8
    ja %3
    mov r11d,ALLOW
    bt r11d,%2
    jnc %3
%endmacro
%if ROUTINE == 1
; Getter returns an immutable, rebased x64 descriptor.
    lea rax,[rel descriptor]
    ret
descriptor equ $$ + INPUT - DEST
%elif ROUTINE == 2
; The registration row selects an adapter-specific constructor. The original
; native routine initializes the entire object before the narrow slot change.
    sub rsp,40
    mov [rsp+48],rcx
    mov [rsp+56],rdx
    call ORIG
    mov rcx,[rsp+48]
    mov rdx,[rsp+56]
    test rcx,rcx
    jz .exit
    cmp dword [rcx+0xcb0],0x130
    jne .exit
    cmp dword [rcx+0xcac],DIE
    jne .exit
%assign idx 0
%rep SLOTS
    lea r10,[rel first+16*idx]
    mov [rdx+START+idx*STRIDE],r10
%assign idx idx+1
%endrep
.exit:
    add rsp,40
    ret
first equ $$ + GET - DEST
%elif ROUTINE == 3
; Preserve all three native reads, validation, error reporting and zero path.
    sub rsp,56
    mov [rsp+0x40],rcx
    mov [rsp+0x48],rdx
    mov [rsp+0x50],r8
    mov [rsp+0x58],r9
    mov r10,[rsp+0x60]
    mov [rsp+0x20],r10
    mov r10,[rsp+0x68]
    mov [rsp+0x28],r10
    mov r10,[rsp+0x70]
    mov [rsp+0x30],r10
    call 0x329480
    test eax,eax
    jnz .exit
    mov rcx,[rsp+0x40]
    admit rcx,r10d,.exit
    mov rdx,[rsp+0x48]
    test rdx,rdx
    jz .exit
    lea r10,[rel original]
    cmp [rdx],r10
    jne .exit
%assign slot 0
%rep 6
    mov rdx,[rsp+0x48+slot*8]
    mov r10,[rel pointers+slot*8]
    mov [rdx],r10
%assign slot slot+1
%endrep
.exit:
    add rsp,56
    ret
original equ $$ + 0x929570 - DEST
pointers equ $$ + INPUT - DEST
%elif ROUTINE == 4
; RBP = native GPU, RSI = per-Falcon node at the final WPR copy. Reserve
; home space and a temporary 84-byte wire record, also on rejected paths.
    sub rsp,120
    admit rbp,r9d,.fallback
%ifndef LATE_GET
    cmp dword [rsi+8],7
    jne .fallback
%endif
    cmp r8d,56
    jne .fallback
    cmp dword [rsi+0xf8],256
    jne .fallback
    mov r10,[rsi+0x178]
    test r10,r10
    jz .fallback
%ifdef LATE_GET
    ; Firmware generation 391 requires an owning secure object. Native AMD64
    ; objects put the secure table at +2A0. Its method 26 is at +370.
    cmp r9d,7
    jb .prior
    mov r11,[rbp+0x1fc8]
    test r11,r11
    jz .prior
    lea rax,[rel secure391]
    cmp [r11+0x370],rax
    jne .prior
    cmp dword [r10],0x290
    jne .prior
    cmp dword [r10+8],2
    jne .prior
    cmp dword [rsi+8],0
    jne .new7
    cmp dword [r10+12],0x1697460
    jne .prior
    cmp dword [r10+0x5c],0x5e00
    jne .fallback
    jmp .zero_data
.new7:
    cmp dword [rsi+8],7
    jne .new1
    cmp dword [r10+12],0x1606806
    jne .prior
    cmp dword [r10+0x5c],0xfd00
    jne .fallback
    cmp dword [r10+0x74],0x3e00
    jne .fallback
    jmp .translate
.new1:
    cmp dword [rsi+8],1
    jne .fallback
    cmp dword [r10+12],0x1698d1a
    jne .prior
    cmp dword [r10+0x5c],0x2800
    jne .fallback
.zero_data:
    cmp dword [r10+0x74],0
    jne .fallback
    jmp .translate
.prior:
    ; Retained older interfaces. Keep their distinct selector requirements.
    cmp dword [rsi+8],1
    jne .old0
    cmp dword [r10],0x290
    jne .fallback
    cmp dword [r10+8],2
    jne .fallback
    cmp dword [r10+12],0x150938c
    jne .fallback
    cmp dword [r10+0x5c],0x2800
    jne .fallback
    cmp dword [r10+0x78],0x1a04
    jne .fallback
    cmp dword [r10+0x80],0x2508
    jne .fallback
    cmp dword [rdx+4],0
    jne .fallback
    cmp dword [rdx+20],0x1a04
    jne .fallback
    cmp dword [rdx+24],0
    jne .fallback
    cmp dword [rdx+36],0x2508
    jne .fallback
    jmp .zero_data
.old0:
    cmp dword [rsi+8],0
    jne .old7
    cmp dword [r10+12],0x1505e13
    jne .fallback
    cmp dword [r10+0x5c],0x5e00
    jne .fallback
    jmp .zero_data
.old7:
    cmp dword [rsi+8],7
    jne .fallback
    cmp dword [r10+12],0x14eb2f7
    je .sec2_size
%endif
    cmp dword [r10+12],0x014a7c8c
    jne .fallback
.sec2_size:
    cmp dword [r10+0x5c],0xfd00
    jne .fallback
.translate:
    xor eax,eax
    mov [rsp+32],rax
    mov [rsp+40],rax
    mov [rsp+48],rax
    mov [rsp+56],rax
    mov [rsp+84],rax
    mov rax,[rdx+4]
    mov [rsp+64],rax
    mov eax,[rdx+12]
    mov [rsp+72],eax
    mov eax,[r10+0x74]
    mov [rsp+76],eax
    mov eax,[rdx+20]
    mov [rsp+80],eax
    mov rax,[rdx+24]
    mov [rsp+92],rax
    mov rax,[rdx+32]
    mov [rsp+100],rax
    mov rax,[rdx+48]
    mov [rsp+108],rax
%ifdef LATE_GET
    cmp dword [rsi+8],0
    jne .ready
    sub dword [rsp+112],12
.ready:
%endif
    lea rdx,[rsp+32]
    mov r8d,84
    call 0x470e0
    add rsp,120
    ret
.fallback:
    add rsp,120
    jmp 0x470e0
%ifdef LATE_GET
secure391 equ $$ + LATE_GET - DEST
%endif
%elif ROUTINE == 5
; Queue selects a callback. The native scheduler is live in RAX.
    lea rdx,[rel legacy]
    admit rcx,r8d,.exit
    lea rdx,[rel worker]
.exit:
    ret
legacy equ $$ + 0x3d8050 - DEST
worker equ $$ + INPUT - DEST
%elif ROUTINE == 6
; Acquire RM ownership before resolving the adapter. Retain the native
; readiness and pending flags. All lock acquisitions have one matching release.
    push rbx
    push rsi
    push rdi
    sub rsp,32
    mov ebx,ecx
    mov rsi,[rel rm_global]
    mov rcx,[rsi+0x2310]
    call 0x63ed0
    test eax,eax
    jnz .done
    mov edx,ebx
    mov rcx,rsi
    call [rsi+0x188]
    test rax,rax
    jz .unlock
    mov rbx,rax
    mov rax,[rbx+0x1e80]
    test rax,rax
    jz .unlock
    mov rdx,rax
    mov rcx,rbx
    call 0x53b60
    test rax,rax
    jz .unlock
    mov rdi,rax
    mov rcx,rbx
    call [rbx+0x1a8]
    test eax,eax
    jz .clear
    cmp byte [rbx+0x960],0
    je .clear
    cmp byte [rbx+0x964],0
    jne .clear
    cmp byte [rbx+0x966],0
    jne .clear
    cmp byte [rbx+0x967],0
    jne .clear
    cmp byte [rbx+0x977],0
    jne .clear
    cmp byte [rdi+0x6cd0],0
    je .clear
    mov rdx,rdi
    mov rcx,rbx
    call [rdi+0x7c8]
.clear:
    mov byte [rdi+0x6cd1],0
.unlock:
    mov ebx,eax
    mov rcx,[rsi+0x2310]
    xor edx,edx
    call 0x63b50
    mov eax,ebx
.done:
    add rsp,32
    pop rdi
    pop rsi
    pop rbx
    ret
rm_global equ $$ + 0x93b270 - DEST
%elif ROUTINE == 7
; XPDM root continuation. Chained to existing native frame.
    test edx,0x80000
    jz .other
    xor eax,eax
    mov [rsp+0x68],rax
    mov dword [rsp+0x6c],0x9870
    jmp 0xcf164
.other:
    mov eax,edx
    shr eax,21
    jmp 0xcf055
%elif ROUTINE == 8
; XP x64 may retain a cache record after the optional compiled result
; was unavailable. The caller handles a null return. No dummy program.
    mov ecx,[rel capacity]
    mov rdx,[rdx+8]
    test rdx,rdx
    ret
capacity equ $$ + 0x93b060 - DEST
%else
%error unknown routine
%endif
