; Native and WOW64 OpenGL setup. The AMD64 fragments are true leaves.
org DEST
%if WIDE
bits 64
%if SITE == 0xed408c
    mov rcx,rbx
%else
    mov rcx,rsi
%endif
    lea rdx,[rel old]
    mov r8d,11
    mov eax,[rcx+0x724]
    test eax,eax
    jle .done
    cmp eax,4096
    ja .done
    mov r10,[rcx+0x728]
    test r10,r10
    jz .done
.next:
    cmp dword [r10],0x9870
    je .present
    add r10,4
    dec eax
    jnz .next
    jmp .done
.present:
    lea rdx,[rel classes]
    inc r8d
.done:
    ret
old equ $$ + STOCK - DEST
%else
bits 32
    lea esp,[esp-8]
    pushfd
    push eax
    push ecx
    push edx
    call .ref
.ref:
    pop eax
    mov dword [esp+20],11
    mov ecx,[esi+0x604]
    test ecx,ecx
    jle .stock
    cmp ecx,4096
    ja .stock
    mov edx,[esi+0x608]
    test edx,edx
    jz .stock
.next:
    cmp dword [edx],0x9870
    je .present
    add edx,4
    dec ecx
    jnz .next
.stock:
    add eax,STOCK-DEST-(.ref-$$)
    jmp .done
.present:
    add eax,classes-.ref
    inc dword [esp+20]
.done:
    mov [esp+16],eax
    pop edx
    pop ecx
    pop eax
    popfd
    jmp SITE+7
%endif
align 4
classes:
    dd 0x9870,0x9770,0x9570,0x9470,0x9270,0x9170,0x9070,0x8570,0x8370,0x8870,0x8270,0x5070
