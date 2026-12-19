/* Assembly design only. Never execute an assembler-produced reference.
 * A future admitted HIA fixture may emit the independently matched static ELF.
 * fd0 is a fresh read-only open description of the original disposable Node
 * directory; the original SQLite writer flock remains held by Rust.
 */
.intel_syntax noprefix
.text
.globl _start
_start:
    cmp qword ptr [rsp], 1
    jne refuse
    sub rsp, 4240
    mov eax, 5                        /* fstat(0) */
    xor edi, edi
    mov rsi, rsp
    syscall
    test rax, rax
    jne dispose_refuse
    mov eax, dword ptr [rsp + 24]
    and eax, 0xffff                   /* expected ordinary private 0700 directory */
    cmp eax, 0x41c0
    jne dispose_refuse
    mov eax, 107                     /* geteuid */
    syscall
    cmp eax, dword ptr [rsp + 28]
    jne dispose_refuse
    mov eax, 72
    xor edi, edi
    mov esi, 3                       /* F_GETFL */
    syscall
    test rax, rax
    js dispose_refuse
    test eax, 0x200003               /* O_PATH | O_ACCMODE; O_RDONLY required */
    jne dispose_refuse
    xor r13d, r13d                   /* three seen bits */
    mov r12d, 4                      /* including EOF and EINTR */
more:
    test r12d, r12d
    jz dispose_refuse
    dec r12d
    mov eax, 217                     /* getdents64(0,buf,4096) */
    xor edi, edi
    lea rsi, [rsp + 144]
    mov edx, 4096
    syscall
    cmp rax, -4
    je more
    test rax, rax
    js dispose_refuse
    jz exhausted
    cmp rax, 4096
    ja dispose_refuse
    lea rbx, [rsp + 144]
    lea rbp, [rbx + rax]
entry:
    mov rax, rbp
    sub rax, rbx
    cmp rax, 24                      /* min Linux dirent64 record extent */
    jb dispose_refuse
    movzx r14d, word ptr [rbx + 16]  /* d_reclen */
    cmp r14d, 24
    jb dispose_refuse
    test r14d, 7
    jnz dispose_refuse
    cmp r14, rax
    ja dispose_refuse
    cmp byte ptr [rbx + 19], 46
    jne owner_name
    cmp byte ptr [rbx + 20], 0
    je dot
    cmp word ptr [rbx + 20], 46     /* '.' then NUL */
    jne not_empty
    mov eax, 2
    jmp seen
dot:
    mov eax, 1
    jmp seen
owner_name:
    cmp r14d, 32
    jb not_empty
    movabs rax, 0x6f6c2e72656e776f
    cmp qword ptr [rbx + 19], rax    /* 'owner.lo' */
    jne not_empty
    cmp word ptr [rbx + 27], 0x6b63 /* 'ck' */
    jne not_empty
    cmp byte ptr [rbx + 29], 0
    jne not_empty
    mov eax, 4
seen:
    test r13d, eax
    jnz dispose_refuse
    or r13d, eax
    add rbx, r14
    cmp rbx, rbp
    jb entry
    jmp more
exhausted:
    cmp r13d, 7
    jne dispose_refuse
    xor r15d, r15d                 /* ordinary original approval eligibility */
    jmp dispose
not_empty:
    mov r15d, 71                   /* original ordinary NAMESPACE_NOT_EMPTY */
    jmp dispose
dispose_refuse:
    mov r15d, 70                   /* unsupported/OS boundary, not namespace result */
dispose:
    mov eax, 3
    xor edi, edi
    syscall                        /* close child duplicate once; don't retry */
    test rax, rax
    jne refuse
    mov edi, r15d
    jmp finish
refuse:
    mov edi, 70
finish:
    mov eax, 60
    syscall
    ud2
