/* Exact review/reconstruction source for the test-only HIA emitter.
 * It has a single fixed owned CWD and literal leaves. No production route. */
.intel_syntax noprefix
.text
.globl _start
_start:
    cmp qword ptr [rsp], 1
    jne no_argument
    sub rsp, 320
    mov r12d, -1
    mov r13d, -1
    mov eax, 257                 /* openat */
    mov edi, -100                /* AT_FDCWD */
    lea rsi, [rip + dot_name]
    mov edx, 0xb0000             /* RDONLY|DIRECTORY|NOFOLLOW|CLOEXEC */
    xor r10d, r10d
    syscall
    test rax, rax
    js error
    mov r12d, eax
    mov eax, 257
    mov edi, r12d
    lea rsi, [rip + lock_name]
    mov edx, 0xa0800             /* RDONLY|NONBLOCK|NOFOLLOW|CLOEXEC */
    xor r10d, r10d
    syscall
    test rax, rax
    js error
    mov r13d, eax
    mov eax, 5                   /* fstat */
    mov edi, r13d
    mov rsi, rsp
    syscall
    test rax, rax
    jne error
    cmp qword ptr [rsp + 16], 1  /* st_nlink */
    jne error
    mov eax, dword ptr [rsp + 24]
    and eax, 0xf000
    cmp eax, 0x8000              /* S_IFREG */
    jne error
    mov eax, 73                  /* flock */
    mov edi, r13d
    mov esi, 6                   /* LOCK_EX | LOCK_NB */
    syscall
    cmp rax, -11                 /* exact ordinary contention */
    je busy
    test rax, rax
    jne error
    mov eax, 262                 /* newfstatat held directory */
    mov edi, r12d
    lea rsi, [rip + lock_name]
    lea rdx, [rsp + 144]
    mov r10d, 0x100              /* AT_SYMLINK_NOFOLLOW */
    syscall
    test rax, rax
    jne error
    cmp qword ptr [rsp + 160], 1
    jne error
    mov eax, dword ptr [rsp + 168]
    and eax, 0xf000
    cmp eax, 0x8000
    jne error
    mov rax, qword ptr [rsp]     /* st_dev */
    cmp rax, qword ptr [rsp + 144]
    jne error
    mov rax, qword ptr [rsp + 8] /* st_ino */
    cmp rax, qword ptr [rsp + 152]
    jne error
    mov eax, 1                   /* write four bytes, not file contents */
    mov edi, 1
    lea rsi, [rip + ready]
    mov edx, 4
    syscall
    cmp rax, 4
    jne error
    mov qword ptr [rsp + 288], 0
    mov word ptr [rsp + 292], 1 /* POLLIN on stdin */
    mov eax, 7                  /* poll */
    lea rdi, [rsp + 288]
    mov esi, 1
    mov edx, 3000
    syscall
    cmp rax, 1
    jne hold_refused
    xor eax, eax                /* read exact one release byte from stdin */
    xor edi, edi
    lea rsi, [rsp + 296]
    mov edx, 1
    syscall
    cmp rax, 1
    jne hold_refused
    cmp byte ptr [rsp + 296], 82 /* ASCII R */
    jne hold_refused
    mov eax, 3                   /* close releases held advisory lock */
    mov edi, r13d
    mov r13d, -1
    syscall
    test rax, rax
    jne error
    mov eax, 3
    mov edi, r12d
    mov r12d, -1
    syscall
    test rax, rax
    jne error
    mov eax, 1
    mov edi, 1
    lea rsi, [rip + released]
    mov edx, 4
    syscall
    cmp rax, 4
    jne error
    xor edi, edi
    jmp exit

busy:
    mov r15d, 73
    jmp cleanup
hold_refused:
    mov r15d, 74
    jmp cleanup
error:
    mov r15d, 70
cleanup:
    test r13d, r13d
    js clean_directory
    mov eax, 3
    mov edi, r13d
    syscall
clean_directory:
    test r12d, r12d
    js clean_exit
    mov eax, 3
    mov edi, r12d
    syscall
clean_exit:
    mov edi, r15d
    jmp exit
no_argument:
    mov edi, 70
exit:
    mov eax, 60
    syscall
    ud2

ready:    .ascii "OLK1"
released: .ascii "REL1"
dot_name: .asciz "."
lock_name:.asciz "owner.lock"
