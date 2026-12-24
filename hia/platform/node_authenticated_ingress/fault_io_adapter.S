.intel_syntax noprefix
.text
.global _start
_start:
    cmp qword ptr [rsp], 1
    jne failure
    and rsp, -16
    sub rsp, 32
    xor r12d, r12d
read_header:
    xor eax, eax
    xor edi, edi
    lea rsi, [rsp+r12]
    mov edx, 8
    sub rdx, r12
    syscall
    cmp rax, -4
    je read_header
    test rax, rax
    jle failure
    add r12, rax
    cmp r12, 8
    jb read_header
    movzx r13d, byte ptr [rsp]
    cmp r13d, 2
    je requested_failure
    cmp r13d, 1
    ja failure
    mov r12d, dword ptr [rsp+4]
    cmp r12d, 8192
    ja failure
    test r12d, r12d
    jz after_output
    mov eax, 9
    xor edi, edi
    mov esi, 8192
    mov edx, 3
    mov r10d, 34
    mov r8, -1
    xor r9d, r9d
    syscall
    test rax, rax
    js failure
    mov r14, rax
    xor r15d, r15d
write_output:
    mov eax, 1
    mov edi, 1
    lea rsi, [r14+r15]
    mov rdx, r12
    sub rdx, r15
    syscall
    cmp rax, -4
    je write_output
    test rax, rax
    jle failure
    add r15, rax
    cmp r15, r12
    jb write_output
after_output:
    test r13d, r13d
    jz success
write_error:
    mov eax, 1
    mov edi, 2
    mov rsi, rsp
    mov edx, 1
    syscall
    cmp rax, -4
    je write_error
    cmp rax, 1
    jne failure
success:
    xor edi, edi
    jmp exit
requested_failure:
    mov edi, 7
    jmp exit
failure:
    mov edi, 65
exit:
    mov eax, 60
    syscall
    ud2
.section .note.GNU-stack,"",@progbits
