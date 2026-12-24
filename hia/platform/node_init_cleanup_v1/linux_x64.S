/* Linux x86-64 SysV transport. Every filesystem decision comes from HIA. */
.text
.hidden trnm_node_init_cleanup_step_hia_v1
.globl trnm_node_init_cleanup_hia_v1
.type trnm_node_init_cleanup_hia_v1,@function
trnm_node_init_cleanup_hia_v1:
    pushq %rbx
    pushq %r12
    pushq %r13
    pushq %r14
    pushq %r15
    subq $96, %rsp
    movq %rdi, %r12
    movq %rsi, %r13
    movq $0, 0(%rsp)
    movq $0, 8(%rsp)
    movq $0, 16(%rsp)
    movq $0, 24(%rsp)
.Lcleanup_step:
    movq %r12, %rdi
    movq %r13, %rsi
    leaq 32(%rsp), %rdx
    movl $64, %ecx
    leaq 0(%rsp), %r8
    movl $32, %r9d
    call trnm_node_init_cleanup_step_hia_v1
    /* Packed result: low32 Core result, high32 ABI status; both must be zero. */
    testq %rax, %rax
    jnz .Lcleanup_contract
    movq 32(%rsp), %r14
    testq %r14, %r14
    jz .Lcleanup_done
    cmpq $1, %r14
    jne .Lcleanup_contract
    movq 56(%rsp), %rbx
    cmpq $15, %rbx
    ja .Lcleanup_contract
    movq 64(%rsp), %rdi
    movq 72(%rsp), %rsi
    movq 80(%rsp), %rdx
    movq 88(%rsp), %r10
    testb $1, %bl
    jz .Lcleanup_arg1
    cmpq %r13, %rdi
    jae .Lcleanup_contract
    addq %r12, %rdi
.Lcleanup_arg1:
    testb $2, %bl
    jz .Lcleanup_arg2
    cmpq %r13, %rsi
    jae .Lcleanup_contract
    addq %r12, %rsi
.Lcleanup_arg2:
    testb $4, %bl
    jz .Lcleanup_arg3
    cmpq %r13, %rdx
    jae .Lcleanup_contract
    addq %r12, %rdx
.Lcleanup_arg3:
    testb $8, %bl
    jz .Lcleanup_syscall
    cmpq %r13, %r10
    jae .Lcleanup_contract
    addq %r12, %r10
.Lcleanup_syscall:
    movq 48(%rsp), %rax
    syscall
    movq %rax, 8(%rsp)
    jmp .Lcleanup_step
.Lcleanup_done:
    movq 40(%rsp), %rax
    jmp .Lcleanup_return
.Lcleanup_contract:
    movabsq $0x100000001, %rax
.Lcleanup_return:
    addq $96, %rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    ret
.size trnm_node_init_cleanup_hia_v1,.-trnm_node_init_cleanup_hia_v1
.section .note.GNU-stack,"",@progbits
