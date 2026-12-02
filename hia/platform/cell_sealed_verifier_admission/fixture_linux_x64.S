/* Exact frozen verifier fstat / predicate / initial seal check on held fd0. */
.intel_syntax noprefix
.text
.globl _start
_start:
    cmp qword ptr [rsp], 1
    jne refuse
    sub rsp, 176
    mov rbx, rsp
    lea rsi, [rbx + 144]
    mov edx, 16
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
    lea rsi, [rbx + 160]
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
    movabs rax, 0x0000000031415343  /* CSA1 and zero padding */
    cmp [rbx + 144], rax
    jne refuse
    mov r14, [rbx + 152]
    test r14, r14
    jz refuse
    cmp r14, 196608
    ja refuse
    mov eax, 5                    /* original fstat(0) before any seal check */
    xor edi, edi
    mov rsi, rbx
    syscall
    test rax, rax
    jne kernel_error
    mov eax, [rbx + 24]
    and eax, 0xffff               /* S_IFMT plus 07777 */
    cmp eax, 0x8100               /* regular file, mode & 07777 == 0400 */
    jne denied
    cmp [rbx + 48], r14
    jne denied
    mov eax, 72
    xor edi, edi
    mov esi, 1034                 /* only after fstat predicates F_GET_SEALS */
    xor edx, edx
    syscall
    test rax, rax
    js kernel_error
    and eax, 47
    cmp eax, 47
    jne denied
    mov rsi, rbx                  /* dev, ino from the fstat of this held FD */
    mov edx, 16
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
denied:
    mov edi, 73                    /* original static predicate failure */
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
    mov edi, 74                    /* outside original calls: framing / transport */
finish:
    mov eax, 60
    syscall
    ud2
