/* Linux x86-64 chmod(0700): HIA validates path, request and EINTR decisions. */
.text
.hidden trnm_node_directory_permissions_step_hia_v1
.globl trnm_node_directory_permissions_hia_v1
.type trnm_node_directory_permissions_hia_v1,@function
trnm_node_directory_permissions_hia_v1:
    pushq %rbx
    pushq %r12
    pushq %r13
    pushq %r14
    pushq %r15
    subq $96, %rsp
    movq %rdi, %r12
    movq %rsi, %r13
    cmpq $17, %r13
    jb .Ldirectory_permissions_contract
    testq %r12, %r12
    jz .Ldirectory_permissions_contract
    cmpl $0, 4(%r12)
    jne .Ldirectory_permissions_contract
    leaq 16(%r12), %rbx
.Ldirectory_permissions_step:
    leaq 16(%rsp), %rdi
    movl $8, %ecx
    movabsq $0xacc0f17e5b30d269, %rax
    rep stosq
    movq %r12, %rdi
    movq %r13, %rsi
    leaq 16(%rsp), %rdx
    movl $64, %ecx
    leaq 80(%rsp), %r8
    xorl %r9d, %r9d
    call trnm_node_directory_permissions_step_hia_v1
    testl %eax, %eax
    jnz .Ldirectory_permissions_contract
    cmpq $0, 32(%rsp)
    jne .Ldirectory_permissions_contract
    cmpq $0, 56(%rsp)
    jne .Ldirectory_permissions_contract
    cmpq $0, 64(%rsp)
    jne .Ldirectory_permissions_contract
    cmpq $0, 72(%rsp)
    jne .Ldirectory_permissions_contract
    movq 16(%rsp), %rax
    testq %rax, %rax
    jz .Ldirectory_permissions_complete
    cmpq $1, %rax
    jne .Ldirectory_permissions_contract
    cmpq $0, 24(%rsp)
    jne .Ldirectory_permissions_contract
    cmpq $90, 40(%rsp)
    jne .Ldirectory_permissions_contract
    cmpq $448, 48(%rsp)
    jne .Ldirectory_permissions_contract
    cmpq $16, %r13
    jne .Ldirectory_permissions_syscall
    cmpq $-4, 8(%rsp)
    jne .Ldirectory_permissions_contract
.Ldirectory_permissions_syscall:
    movq 40(%rsp), %rax
    movq %rbx, %rdi
    movq 48(%rsp), %rsi
    syscall
    movq %rax, 8(%rsp)
    movabsq $0x000000013150444e, %rax
    movq %rax, 0(%rsp)
    movq %rsp, %r12
    movl $16, %r13d
    jmp .Ldirectory_permissions_step
.Ldirectory_permissions_complete:
    cmpq $0, 40(%rsp)
    jne .Ldirectory_permissions_contract
    cmpq $0, 48(%rsp)
    jne .Ldirectory_permissions_contract
    movq 24(%rsp), %rax
    testq %rax, %rax
    jnz .Ldirectory_permissions_error
    cmpq $16, %r13
    jne .Ldirectory_permissions_contract
    cmpq $0, 8(%rsp)
    jne .Ldirectory_permissions_contract
    jmp .Ldirectory_permissions_return
.Ldirectory_permissions_error:
    cmpq $16, %r13
    je .Ldirectory_permissions_kernel_error
    movabsq $0x100000002, %rdx
    cmpq %rdx, %rax
    jne .Ldirectory_permissions_contract
    jmp .Ldirectory_permissions_return
.Ldirectory_permissions_kernel_error:
    cmpq $1, %rax
    jb .Ldirectory_permissions_contract
    cmpq $4095, %rax
    ja .Ldirectory_permissions_contract
    cmpq $4, %rax
    je .Ldirectory_permissions_contract
    movq 8(%rsp), %rdx
    negq %rdx
    cmpq %rax, %rdx
    jne .Ldirectory_permissions_contract
    jmp .Ldirectory_permissions_return
.Ldirectory_permissions_contract:
    movabsq $0x100000001, %rax
.Ldirectory_permissions_return:
    addq $96, %rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    ret
.size trnm_node_directory_permissions_hia_v1,.-trnm_node_directory_permissions_hia_v1
.section .note.GNU-stack,"",@progbits
