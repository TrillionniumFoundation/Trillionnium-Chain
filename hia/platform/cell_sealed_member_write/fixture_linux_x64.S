/* One original sealed-loader copy block onto its still-unsealed held memfd. */
.intel_syntax noprefix
.text
.globl _start
_start:
    cmp qword ptr [rsp], 1
    jne refuse
    sub rsp, 65792
    mov rbx, rsp
    lea rsi, [rbx + 144]
    mov edx, 40
    call exact_read
    movabs rax, 0x0000000031575343    /* "CSW1", followed by zero */
    cmp qword ptr [rbx + 144], rax
    jne refuse
    mov r14, [rbx + 152]            /* original committed cursor */
    mov r15, [rbx + 160]            /* exact new byte count */
    test r15, r15
    jz refuse
    cmp r15, 65536
    ja refuse
    cmp r14, 1048576
    ja refuse
    lea rax, [r14 + r15]
    cmp rax, 1048576
    ja refuse
    call held_state
    lea rsi, [rbx + 192]
    mov rdx, r15
    call exact_read
    mov r13d, 8
eof:
    xor eax, eax
    xor edi, edi
    lea rsi, [rbx + 184]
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
    call held_state                 /* still same open-file position before mutation */
    lea rsi, [rbx + 192]
    mov rdx, r15
    mov r13d, 8
write_more:
    mov eax, 1
    mov edi, 1
    syscall
    cmp rax, -4
    jne write_done
    dec r13d
    jne write_more
    jmp refuse
write_done:
    test rax, rax
    jle refuse
    cmp rax, rdx
    ja refuse
    add rsi, rax
    sub rdx, rax
    jne write_more
    add r14, r15
    call held_state
    xor edi, edi
    jmp finish
refuse:
    mov edi, 74
finish:
    mov eax, 60
    syscall
    ud2

exact_read:
    mov r13d, 8
read_more:
    xor eax, eax
    xor edi, edi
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
    ret

held_state:
    mov eax, 5                    /* fstat(1, original held description) */
    mov edi, 1
    mov rsi, rbx
    syscall
    test rax, rax
    jne refuse
    mov rax, [rbx + 168]          /* exact original dev + inode */
    cmp [rbx], rax
    jne refuse
    mov rax, [rbx + 176]
    cmp [rbx + 8], rax
    jne refuse
    cmp qword ptr [rbx + 16], 0
    jne refuse
    cmp dword ptr [rbx + 24], 0x81b6
    jne refuse
    cmp [rbx + 48], r14
    jne refuse
    mov eax, 72
    mov edi, 1
    mov esi, 3                    /* F_GETFL */
    syscall
    test rax, rax
    js refuse
    and eax, 0x200403             /* O_PATH | O_APPEND | O_ACCMODE */
    cmp eax, 2                    /* original O_RDWR */
    jne refuse
    mov eax, 72
    mov edi, 1
    mov esi, 1034                 /* F_GET_SEALS */
    syscall
    cmp rax, 32                   /* precisely initial F_SEAL_EXEC */
    jne refuse
    mov eax, 8
    mov edi, 1
    xor esi, esi
    mov edx, 1                    /* SEEK_CUR; does not move cursor */
    syscall
    cmp rax, r14
    jne refuse
    ret
