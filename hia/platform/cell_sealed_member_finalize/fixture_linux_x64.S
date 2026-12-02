/* Apply the original fixed readonly mode and exact five seals to the held memfd. */
.intel_syntax noprefix
.text
.globl _start
_start:
    cmp qword ptr [rsp], 1
    jne refuse
    sub rsp, 192
    mov rbx, rsp
    lea rsi, [rbx + 144]
    mov edx, 32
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
    mov r13d, 8
eof:
    xor eax, eax
    xor edi, edi
    lea rsi, [rbx + 176]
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
    movabs rax, 0x0000000031465343   /* "CSF1" + zero padding */
    cmp [rbx + 144], rax
    jne refuse
    mov r14, [rbx + 168]           /* expected extent and shared cursor */
    test r14, r14
    jz refuse
    cmp r14, 1048576
    ja refuse
    mov r12d, 0x81b6              /* initial S_IFREG | 0666 */
    mov r15d, 32                  /* initial NOEXEC */
    call held_state
    mov eax, 91                   /* fchmod(1, 0400) */
    mov edi, 1
    mov esi, 256
    syscall
    test rax, rax
    jne kernel_error
    mov r12d, 0x8100
    call held_state
    mov eax, 72                   /* fcntl(1,F_ADD_SEALS,original required set) */
    mov edi, 1
    mov esi, 1033
    mov edx, 47                   /* EXEC | WRITE | SHRINK | GROW | SEAL */
    syscall
    test rax, rax
    jne kernel_error
    mov r15d, 47
    call held_state
    xor edi, edi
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
    mov eax, 5                    /* fstat(1, original held description) */
    mov edi, 1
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
    cmp [rbx + 24], r12d
    jne refuse
    cmp [rbx + 48], r14
    jne refuse
    mov eax, 72
    mov edi, 1
    mov esi, 3                    /* F_GETFL */
    syscall
    test rax, rax
    js refuse
    and eax, 0x200403
    cmp eax, 2
    jne refuse
    mov eax, 72
    mov edi, 1
    mov esi, 1034                 /* F_GET_SEALS */
    syscall
    cmp rax, r15
    jne refuse
    mov eax, 8
    mov edi, 1
    xor esi, esi
    mov edx, 1                    /* check only, never set shared position */
    syscall
    cmp rax, r14
    jne refuse
    ret
