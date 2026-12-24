/* Private one-marker write over the original freshly opened description. */
.intel_syntax noprefix
.text
.globl _start
_start:
    cmp qword ptr [rsp], 1
    jne refuse
    sub rsp, 400
    mov eax, 5
    mov edi, 1
    mov rsi, rsp
    syscall
    test rax, rax
    jne refuse
    cmp qword ptr [rsp + 16], 1    /* st_nlink */
    jne refuse
    cmp dword ptr [rsp + 24], 0x8180 /* regular, exact 0600 */
    jne refuse
    cmp qword ptr [rsp + 48], 0    /* st_size */
    jne refuse
    mov eax, 72
    mov edi, 1
    mov esi, 3                    /* fcntl(F_GETFL) */
    syscall
    test rax, rax
    js refuse
    and eax, 0x200403              /* O_PATH | O_APPEND | O_ACCMODE */
    cmp eax, 1                    /* O_WRONLY */
    jne refuse
    mov eax, 8
    mov edi, 1
    xor esi, esi
    mov edx, 1                    /* lseek(1, 0, SEEK_CUR) */
    syscall
    test rax, rax
    jne refuse
    xor r12d, r12d
    mov r13d, 8
read_more:
    mov eax, 0
    xor edi, edi
    lea rsi, [rsp + r12 + 144]
    mov edx, 235
    sub rdx, r12
    syscall
    cmp rax, -4
    jne got
    dec r13d
    jne read_more
    jmp refuse
got:
    test rax, rax
    js refuse
    jz received
    cmp rax, rdx
    ja refuse
    add r12, rax
    cmp r12, 234
    ja refuse
    jmp read_more
received:
    cmp r12, 234                 /* no write before exact bytes and true EOF */
    jne refuse
    mov eax, 3
    xor edi, edi
    syscall
    test rax, rax
    jne refuse
    xor r12d, r12d
    mov r13d, 8
write_more:
    mov eax, 1
    mov edi, 1
    lea rsi, [rsp + r12 + 144]
    mov edx, 234
    sub rdx, r12
    syscall
    cmp rax, -4
    jne written
    dec r13d
    jne write_more
    jmp refuse
written:
    test rax, rax
    jle refuse
    cmp rax, rdx
    ja refuse
    add r12, rax
    cmp r12, 234
    jne write_more
    mov r13d, 8
sync:
    mov eax, 74                 /* fsync(1) */
    mov edi, 1
    syscall
    cmp rax, -4
    jne synced
    dec r13d
    jne sync
    jmp refuse
synced:
    test rax, rax
    jne refuse
    mov eax, 8
    mov edi, 1
    xor esi, esi
    mov edx, 1
    syscall
    cmp rax, 234
    jne refuse
    mov eax, 3
    mov edi, 1
    syscall
    test rax, rax
    jne refuse
    xor edi, edi
    jmp finish
refuse:
    mov edi, 70
finish:
    mov eax, 60
    syscall
    ud2
