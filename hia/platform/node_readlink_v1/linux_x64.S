/* Linux x86-64 one-call readlink transport. HIA validates and decides each phase. */
.text
.hidden trnm_node_readlink_step_hia_v1
.globl trnm_node_readlink_hia_v1
.type trnm_node_readlink_hia_v1,@function
trnm_node_readlink_hia_v1:
    pushq %rbx
    pushq %r12
    pushq %r13
    pushq %r14
    pushq %r15
    subq $128, %rsp
    movq %rdi, %rbx
    movq %rsi, %r12
    movq %rdx, %r13
    movq %rcx, %r14
    movq %r8, %r15
    cmpq $33, %r12
    jb .Lreadlink_contract
    cmpq %r14, 8(%rbx)
    jne .Lreadlink_contract
    leaq 32(%rsp), %rdx
    movl $64, %ecx
    leaq 96(%rsp), %r8
    xorl %r9d, %r9d
    call trnm_node_readlink_step_hia_v1
    testl %eax, %eax
    jnz .Lreadlink_contract
    cmpq %r14, 64(%rsp)
    jne .Lreadlink_contract
    cmpq $0, 80(%rsp)
    jne .Lreadlink_contract
    cmpq $0, 88(%rsp)
    jne .Lreadlink_contract
    cmpq $0, 56(%rsp)
    jne .Lreadlink_contract
    cmpq $0, 32(%rsp)
    je .Lreadlink_path_error
    cmpq $1, 32(%rsp)
    jne .Lreadlink_contract
    cmpq $89, 40(%rsp)
    jne .Lreadlink_contract
    cmpq $0, 48(%rsp)
    jne .Lreadlink_contract
    cmpq $1, 72(%rsp)
    jne .Lreadlink_contract
    movl $89, %eax
    leaq 32(%rbx), %rdi
    movq %r13, %rsi
    movq %r14, %rdx
    syscall
    movq %rax, 16(%rsp)
    movq 0(%rbx), %rax
    movq %rax, 0(%rsp)
    movl $1, 4(%rsp)
    movq %r14, 8(%rsp)
    movq $0, 24(%rsp)
    movq %rsp, %rdi
    movl $32, %esi
    leaq 32(%rsp), %rdx
    movl $64, %ecx
    leaq 96(%rsp), %r8
    xorl %r9d, %r9d
    call trnm_node_readlink_step_hia_v1
    testl %eax, %eax
    jnz .Lreadlink_contract
    cmpq $0, 32(%rsp)
    jne .Lreadlink_contract
    cmpq $0, 40(%rsp)
    jne .Lreadlink_contract
    cmpq %r14, 64(%rsp)
    jne .Lreadlink_contract
    cmpq $0, 72(%rsp)
    jne .Lreadlink_contract
    cmpq $0, 80(%rsp)
    jne .Lreadlink_contract
    cmpq $0, 88(%rsp)
    jne .Lreadlink_contract
    movq 48(%rsp), %rax
    testq %rax, %rax
    jz .Lreadlink_success
    cmpq $4095, %rax
    ja .Lreadlink_contract
    cmpq $0, 56(%rsp)
    jne .Lreadlink_contract
    jmp .Lreadlink_return
.Lreadlink_path_error:
    cmpq $0, 40(%rsp)
    jne .Lreadlink_contract
    cmpq $0, 72(%rsp)
    jne .Lreadlink_contract
    movabsq $0x100000002, %rax
    cmpq %rax, 48(%rsp)
    jne .Lreadlink_contract
    jmp .Lreadlink_return
.Lreadlink_success:
    movq 56(%rsp), %rdx
    cmpq %r14, %rdx
    ja .Lreadlink_contract
    movq %rdx, (%r15)
    xorl %eax, %eax
    jmp .Lreadlink_return
.Lreadlink_contract:
    movabsq $0x100000001, %rax
.Lreadlink_return:
    addq $128, %rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    ret
.size trnm_node_readlink_hia_v1,.-trnm_node_readlink_hia_v1
.section .note.GNU-stack,"",@progbits
