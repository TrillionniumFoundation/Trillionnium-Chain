/* Private synchronization of the original already open directory fd. */
.intel_syntax noprefix
.text
.globl _start
_start:
    cmp qword ptr [rsp], 1
    jne refuse
    sub rsp, 144
    mov eax, 5
    xor edi, edi
    mov rsi, rsp
    syscall                        /* fstat(0) */
    test rax, rax
    jne refuse
    mov eax, dword ptr [rsp + 24]
    and eax, 0xf000
    cmp eax, 0x4000                /* directory only */
    jne refuse
    mov eax, 72
    xor edi, edi
    mov esi, 3                    /* fcntl F_GETFL */
    syscall
    test rax, rax
    js refuse
    test eax, 0x200003            /* O_PATH | O_ACCMODE */
    jne refuse
    mov r12d, 8
sync:
    mov eax, 74                    /* actual fsync(0) */
    xor edi, edi
    syscall
    cmp rax, -4
    jne synced
    dec r12d
    jne sync
    jmp refuse
synced:
    test rax, rax
    jne refuse
    mov eax, 3                    /* close child duplicate once */
    xor edi, edi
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
