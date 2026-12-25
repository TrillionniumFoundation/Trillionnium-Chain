/* Linux x86-64 raw getcwd transport. HIA owns request and signed-result decisions. */
.text
.hidden trnm_node_getcwd_step_hia_v1
.globl trnm_node_getcwd_hia_v1
.type trnm_node_getcwd_hia_v1,@function
trnm_node_getcwd_hia_v1:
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
    cmpq $32, %r12
    jne .Lgetcwd_contract
    cmpq %r14, 8(%rbx)
    jne .Lgetcwd_contract
    leaq 32(%rsp), %rdx
    movl $64, %ecx
    leaq 96(%rsp), %r8
    xorl %r9d, %r9d
    call trnm_node_getcwd_step_hia_v1
    testl %eax, %eax
    jnz .Lgetcwd_contract
    cmpq %r14, 64(%rsp)
    jne .Lgetcwd_contract
    cmpq $0, 80(%rsp)
    jne .Lgetcwd_contract
    cmpq $0, 88(%rsp)
    jne .Lgetcwd_contract
    cmpq $0, 56(%rsp)
    jne .Lgetcwd_contract
    cmpq $1, 32(%rsp)
    jne .Lgetcwd_contract
    cmpq $79, 40(%rsp)
    jne .Lgetcwd_contract
    cmpq $0, 48(%rsp)
    jne .Lgetcwd_contract
    cmpq $1, 72(%rsp)
    jne .Lgetcwd_contract
    movl $79, %eax
    movq %r13, %rdi
    movq %r14, %rsi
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
    call trnm_node_getcwd_step_hia_v1
    testl %eax, %eax
    jnz .Lgetcwd_contract
    cmpq $0, 32(%rsp)
    jne .Lgetcwd_contract
    cmpq $0, 40(%rsp)
    jne .Lgetcwd_contract
    cmpq %r14, 64(%rsp)
    jne .Lgetcwd_contract
    cmpq $0, 72(%rsp)
    jne .Lgetcwd_contract
    cmpq $0, 80(%rsp)
    jne .Lgetcwd_contract
    cmpq $0, 88(%rsp)
    jne .Lgetcwd_contract
    movq 48(%rsp), %rax
    testq %rax, %rax
    jz .Lgetcwd_success
    cmpq $4095, %rax
    ja .Lgetcwd_contract
    cmpq $0, 56(%rsp)
    jne .Lgetcwd_contract
    jmp .Lgetcwd_return
.Lgetcwd_success:
    movq 56(%rsp), %rdx
    cmpq $2, %rdx
    jb .Lgetcwd_contract
    cmpq %r14, %rdx
    ja .Lgetcwd_contract
    movq %rdx, (%r15)
    xorl %eax, %eax
    jmp .Lgetcwd_return
.Lgetcwd_contract:
    movabsq $0x100000001, %rax
.Lgetcwd_return:
    addq $128, %rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    ret
.size trnm_node_getcwd_hia_v1,.-trnm_node_getcwd_hia_v1
.section .note.GNU-stack,"",@progbits
