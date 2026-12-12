/* Private read-only observation of an inherited regular initialization marker. */
.intel_syntax noprefix
.text
.globl _start
_start:
    cmp qword ptr [rsp], 1
    jne refuse
    sub rsp, 400
    mov eax, 5
    xor edi, edi
    mov rsi, rsp
    syscall                      /* fstat(0) */
    test rax, rax
    jne refuse
    cmp qword ptr [rsp + 16], 1
    jne refuse
    mov eax, dword ptr [rsp + 24]
    and eax, 0xf000
    cmp eax, 0x8000
    jne refuse
    mov dword ptr [rsp + 144], 0x314b4d49 /* IMK1 */
    xor r12d, r12d
    mov r13d, 8
next:
    cmp r12, 235
    je ready
    mov eax, 17
    xor edi, edi
    lea rsi, [rsp + r12 + 152]
    mov edx, 235
    sub rdx, r12
    mov r10, r12
    syscall                      /* pread64(0, destination, left, total) */
    cmp rax, -4
    jne progress
    dec r13d
    jne next
    jmp refuse
progress:
    test rax, rax
    js refuse
    jz ready
    cmp rax, rdx
    ja refuse
    add r12, rax
    jmp next
ready:
    mov dword ptr [rsp + 148], r12d
    mov eax, 3
    xor edi, edi
    syscall                      /* close child duplicate before publishing */
    test rax, rax
    jne refuse
    mov eax, 1
    mov edi, 1
    lea rsi, [rsp + 144]
    lea rdx, [r12 + 8]
    syscall                      /* header plus actual retained prefix */
    cmp rax, rdx
    jne refuse
    xor edi, edi
    jmp finish
refuse:
    mov edi, 70
finish:
    mov eax, 60
    syscall
    ud2
