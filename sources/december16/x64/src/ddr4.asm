bits 64
org DEST
; AMD64 adapter offsets are derived from the stock memory / timing paths.
; All fragments are continuations. No prologue or change in RSP, and any
; calls use the original caller's outgoing home and stack parameter area.
%macro dd_die 2
    cmp dword [%1+0xcac],8
    jne %2
    cmp dword [%1+0xcb0],0x130
    jne %2
%endmacro
%macro dd_active 3
    dd_die %1,%3
    cmp [%1+0x1e28],%2
    jne %3
    cmp dword [%2+0x140c],12
    jne %3
%endmacro
%if WHICH == 0
; Capture the decoded ROM byte as seven-bit VREF in a caller-owned local
; before the native post-processor consumes this row. Do not fetch twice.
    mov r11,rax
    test rax,rax
    jz .none
    mov byte [rsp+0x28],0
    dd_die rsi,.native
    cmp dword [rbx+0x140c],12
    jne .native
    movzx eax,byte [r11+0x42]
    shl eax,4
    or al,[r11+0x41]
    and al,0x7f
    or al,0x80
    mov [rsp+0x28],al
.native:
    jmp 0x273b8a
.none:
    jmp 0x273b81
%elif WHICH == 1
    test eax,eax
    jnz .done
    movzx edx,byte [rsp+0x28]
    test dl,0x80
    jz .native
    ; FB capability bit 53, high DWORD of the 64-bit mask at 1410.
    test dword [rbx+0x1414],0x200000
    jz .native
    mov ecx,[rdi+0x180]
    and edx,0x7f
    and ecx,0xffffff80
    or ecx,edx
    mov [rdi+0x180],ecx
.native:
    cmp dword [rbx+0x140c],0x10
    jmp 0x273c29
.done:
    jmp 0x273c3d
%elif WHICH == 2
; This point is specific to the V11 flags5 decode. Preserve bits 4..6
; and admit bit 7 on DDR4 GP108 only.
    test cl,0x80
    jz .native
    dd_die r14,.native
    mov rax,[r14+0x1e28]
    test rax,rax
    jz .native
    cmp dword [rax+0x140c],12
    jne .native
    or dword [rbx+0x14],4
.native:
    mov eax,ecx
    shr eax,4
    jmp 0x34cc45
%elif WHICH == 3
; The native XP routine matches all three reads and ordered script writes.
; The 4th/5th arguments are clock and write-clock enables, respectively.
    dd_active rsi,rdi,.native
    mov eax,[r12+0x260]
    mov r9d,eax
    shr r9d,28
    and r9d,1
    shr eax,29
    and eax,1
    mov [rsp+0x20],eax
    mov r8,rbp
    mov rdx,rdi
    mov rcx,rsi
    call 0x274180
.native:
    cmp [rdi+0xea1],r14b
    jmp 0x2e8895
%elif WHICH == 4
    dd_active rsi,rdi,.native
    jmp 0x2e88cb
.native:
    cmp [rdi+0xeaf],r14b
    jmp 0x2e88c9
%elif WHICH == 5
    dd_active rsi,rdi,.native
    mov eax,[rsp+0x54]
    mov [rsp+0x28],eax
    lea rax,[rsp+0x160]
    mov [rsp+0x20],rax
    mov r9d,[r12+0x264]
    mov r8,rbp
    mov rdx,rdi
    mov rcx,rsi
    call CALIBRATE
    jmp 0x2e89ee
.native:
    cmp [rsp+0x54],r14d
    jmp 0x2e8938
%elif WHICH == 6
; This stock path retains the training flags in EBP. Reuse the selected
; timing value for the eight lanes in a single-partition configuration.
    dd_active r12,rsi,.native
    cmp dword [rsi+0x3468],1
    jne .native
    test ebp,0x80000
    jnz .native
    mov r9d,[rdi+0x288]
    mov r8,r13
    mov rdx,rsi
    mov rcx,r12
    call BARREL
.native:
    test r14b,r14b
    mov r14,[rsp+0x38]
    jmp 0x2838fa
%else
%error Unrecognized DDR4 path
%endif
