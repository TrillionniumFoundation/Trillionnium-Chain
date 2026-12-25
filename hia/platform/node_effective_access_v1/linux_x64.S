/* glibc 2.39 F_OK/AT_EACCESS existence check, with HIA-owned ENOSYS routing. */
.text
.hidden trnm_node_effective_access_step_hia_v1
.globl trnm_node_effective_access_hia_v1
.type trnm_node_effective_access_hia_v1,@function
trnm_node_effective_access_hia_v1:
    pushq %rbx
    pushq %r12
    pushq %r13
    subq $256, %rsp
    movq %rdi, %rbx
    cmpq $33, %rsi
    jb .Leaccess_contract
    movq 8(%rbx), %r12
    xorl %r13d, %r13d
    leaq 32(%rsp), %rdx
    movl $64, %ecx
    leaq 96(%rsp), %r8
    xorl %r9d, %r9d
    call trnm_node_effective_access_step_hia_v1
.Leaccess_dispatch:
    testl %eax, %eax
    jnz .Leaccess_contract
    cmpq %r12, 64(%rsp)
    jne .Leaccess_contract
    cmpq $1, %r12
    ja .Leaccess_contract
    cmpq $0, 80(%rsp)
    jne .Leaccess_contract
    cmpq $0, 88(%rsp)
    jne .Leaccess_contract
    cmpq $0, 32(%rsp)
    je .Leaccess_done
    cmpq $1, 32(%rsp)
    jne .Leaccess_contract
    cmpq $0, 48(%rsp)
    jne .Leaccess_contract
    testq %r13, %r13
    jz .Leaccess_first
    cmpq $1, %r13
    jne .Leaccess_contract
    cmpq $38, 72(%rsp)
    jne .Leaccess_contract
    testq %r12, %r12
    jnz .Leaccess_stat
    cmpq $269, 40(%rsp)
    jne .Leaccess_contract
    cmpq $2, 56(%rsp)
    jne .Leaccess_contract
    movl $269, %eax
    xorl %edx, %edx
    xorl %r10d, %r10d
    jmp .Leaccess_call
.Leaccess_stat:
    cmpq $262, 40(%rsp)
    jne .Leaccess_contract
    cmpq $3, 56(%rsp)
    jne .Leaccess_contract
    movl $262, %eax
    leaq 96(%rsp), %rdx
    xorl %r10d, %r10d
    jmp .Leaccess_call
.Leaccess_first:
    cmpq $439, 40(%rsp)
    jne .Leaccess_contract
    cmpq $1, 56(%rsp)
    jne .Leaccess_contract
    cmpq $0, 72(%rsp)
    jne .Leaccess_contract
    movl $439, %eax
    xorl %edx, %edx
    movl $512, %r10d
.Leaccess_call:
    movq 56(%rsp), %r13
    movl $0x3141454e, 0(%rsp)
    movl %r13d, 4(%rsp)
    movq %r12, 8(%rsp)
    movq 72(%rsp), %rcx
    movq %rcx, 24(%rsp)
    movq $-100, %rdi
    leaq 32(%rbx), %rsi
    syscall
    movq %rax, 16(%rsp)
    movq %rsp, %rdi
    movl $32, %esi
    leaq 32(%rsp), %rdx
    movl $64, %ecx
    leaq 240(%rsp), %r8
    xorl %r9d, %r9d
    call trnm_node_effective_access_step_hia_v1
    jmp .Leaccess_dispatch
.Leaccess_done:
    cmpq $0, 40(%rsp)
    jne .Leaccess_contract
    cmpq $0, 56(%rsp)
    jne .Leaccess_contract
    movq 48(%rsp), %rax
    testq %r13, %r13
    jz .Leaccess_path_error
    cmpq $1, %r13
    jne .Leaccess_after_fallback
    cmpq $0, 72(%rsp)
    jne .Leaccess_contract
    jmp .Leaccess_status
.Leaccess_after_fallback:
    cmpq $38, 72(%rsp)
    jne .Leaccess_contract
.Leaccess_status:
    cmpq $4095, %rax
    ja .Leaccess_contract
    jmp .Leaccess_return
.Leaccess_path_error:
    cmpq $0, 72(%rsp)
    jne .Leaccess_contract
    movabsq $0x100000002, %rdx
    cmpq %rdx, %rax
    jne .Leaccess_contract
    jmp .Leaccess_return
.Leaccess_contract:
    movabsq $0x100000001, %rax
.Leaccess_return:
    addq $256, %rsp
    popq %r13
    popq %r12
    popq %rbx
    ret
.size trnm_node_effective_access_hia_v1,.-trnm_node_effective_access_hia_v1
.section .note.GNU-stack,"",@progbits
