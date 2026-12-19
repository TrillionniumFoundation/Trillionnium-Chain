/* Test-only fixed existing owner.lock inherited as standard input.
 * No opens. The original safe parent already owns the file description. */
.intel_syntax noprefix
.text
.globl _start
_start:
    cmp qword ptr [rsp], 1
    jne reject
    sub rsp, 288
    mov eax, 5
    xor edi, edi
    mov rsi, rsp
    syscall                     /* fstat(0) */
    test rax, rax
    jne reject
    cmp qword ptr [rsp + 16], 1
    jne reject
    mov eax, dword ptr [rsp + 24]
    and eax, 0xf000
    cmp eax, 0x8000
    jne reject
    mov eax, 262
    mov edi, -100
    lea rsi, [rip + lock_name]
    lea rdx, [rsp + 144]
    mov r10d, 0x100
    syscall                     /* one literal no-follow name observation */
    test rax, rax
    jne reject
    cmp qword ptr [rsp + 160], 1
    jne reject
    mov eax, dword ptr [rsp + 168]
    and eax, 0xf000
    cmp eax, 0x8000
    jne reject
    mov rax, qword ptr [rsp]
    cmp rax, qword ptr [rsp + 144]
    jne reject
    mov rax, qword ptr [rsp + 8]
    cmp rax, qword ptr [rsp + 152]
    jne reject
    mov eax, 73
    xor edi, edi
    mov esi, 6
    syscall                     /* actual nonblocking exclusive flock */
    cmp rax, -11
    je busy
    test rax, rax
    jne reject
    mov eax, 1
    mov edi, 1
    lea rsi, [rip + held]
    mov edx, 4
    syscall
    cmp rax, 4
    jne reject
    xor edi, edi
    jmp exit
busy:
    mov edi, 73
    jmp exit
reject:
    mov edi, 70
exit:
    mov eax, 60
    syscall                     /* close duplicate; parent still owns OFD */
    ud2
held: .ascii "OLF1"
lock_name: .asciz "owner.lock"
