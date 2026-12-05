/* Read one exact original verifier block on its same fully sealed memfd. */
.intel_syntax noprefix
.text
.globl _start
_start:
    cmp qword ptr [rsp], 1
    jne refuse
    sub rsp, 65792
    mov rbx, rsp
    lea rsi, [rbx + 144]
    mov edx, 56
    mov r13d, 8
read_more:
    xor eax, eax
    mov edi, 2
    syscall
    cmp rax, -4
    jne read_done
    dec r13d
    jne read_more
    jmp refuse
read_done:
    test rax, rax
    jle refuse
    cmp rax, rdx
    ja refuse
    add rsi, rax
    sub rdx, rax
    jne read_more
    mov r13d, 8
eof:
    xor eax, eax
    mov edi, 2
    lea rsi, [rbx + 200]
    mov edx, 1
    syscall
    cmp rax, -4
    jne received
    dec r13d
    jne eof
    jmp refuse
received:
    test rax, rax
    jne refuse
    movabs rax, 0x0000000031565343  /* CSV1 and zero padding */
    cmp [rbx + 144], rax
    jne refuse
    mov r14, [rbx + 168]            /* exact immutable extent */
    test r14, r14
    jz refuse
    cmp r14, 196608
    ja refuse
    mov r12, [rbx + 176]            /* exact shared cursor; never set */
    cmp r12, r14
    ja refuse
    mov r10, [rbx + 184]            /* aligned original read offset */
    cmp r10, r14
    jae refuse
    test r10, 65535
    jne refuse
    mov r15, r14
    sub r15, r10
    mov eax, 65536
    cmp r15, rax
    cmova r15, rax
    cmp r15, [rbx + 192]
    jne refuse
    call held_state
    lea rsi, [rbx + 208]
    mov rdx, r15
pread_more:
    mov eax, 17                    /* pread64(fd0, buf, remaining, offset) */
    xor edi, edi
    syscall
    cmp rax, -4
    je pread_more
    test rax, rax
    js kernel_error
    jz short_eof
    cmp rax, rdx
    ja refuse
    add rsi, rax
    add r10, rax
    sub rdx, rax
    jne pread_more
    call held_state
    lea rsi, [rbx + 208]
    mov rdx, r15
emit_more:
    mov eax, 1
    mov edi, 1
    syscall
    cmp rax, -4
    je emit_more
    test rax, rax
    jle refuse
    cmp rax, rdx
    ja refuse
    add rsi, rax
    sub rdx, rax
    jne emit_more
    xor edi, edi
    jmp finish
short_eof:
    mov edi, 75
    jmp finish
kernel_error:
    neg rax
    cmp rax, 1
    jb refuse
    cmp rax, 127
    ja refuse
    lea edi, [rax + 128]
    jmp finish
refuse:
    mov edi, 74
finish:
    mov eax, 60
    syscall
    ud2

held_state:
    mov eax, 5                    /* fstat(0, original held description) */
    xor edi, edi
    mov rsi, rbx
    syscall
    test rax, rax
    jne refuse
    mov rax, [rbx + 152]
    cmp [rbx], rax
    jne refuse
    mov rax, [rbx + 160]
    cmp [rbx + 8], rax
    jne refuse
    cmp qword ptr [rbx + 16], 0
    jne refuse
    cmp dword ptr [rbx + 24], 0x8100
    jne refuse
    cmp [rbx + 48], r14
    jne refuse
    mov eax, 72
    xor edi, edi
    mov esi, 3                    /* F_GETFL */
    syscall
    test rax, rax
    js refuse
    and eax, 0x200403
    cmp eax, 2
    jne refuse
    mov eax, 72
    xor edi, edi
    mov esi, 1034                 /* F_GET_SEALS */
    syscall
    cmp rax, 47
    jne refuse
    mov eax, 8
    xor edi, edi
    xor esi, esi
    mov edx, 1                    /* check only, never set shared position */
    syscall
    cmp rax, r12
    jne refuse
    ret
