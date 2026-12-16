bits 64
org DEST
provider equ $$+LATE-DEST
statuses equ $$+STATUS-DEST
%macro guard 1
    mov r10,[rsi+0x1fc8]
    test r10,r10
    jz %1
    lea r11,[rel provider]
    cmp [r10+0x370],r11
    jne %1
%endmacro
%if WHICH == 0
    guard .native
    lea r9,[rel statuses]
    call TRANSLATE
    test eax,eax
    jnz 0x399b65
    jmp 0x399b43
.native:
    call 0x3973a0
    jmp 0x399b1f
%elif WHICH == 1
    movzx eax,byte [rdi+1]
    cmp eax,0x30
    jae .native
    guard .native
    jmp 0x397441
.native:
    mov r8d,[rsp+0x108]
    jmp 0x397457
%else
%error Unknown PMU bootstrap site
%endif
