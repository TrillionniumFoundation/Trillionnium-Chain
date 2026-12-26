/* Linux x86-64 exclusive marker create: HIA actions and one owned-descriptor transfer. */
.text
.hidden trnm_node_marker_create_step_hia_v1
.globl trnm_node_marker_create_hia_v1
.type trnm_node_marker_create_hia_v1,@function
trnm_node_marker_create_hia_v1:
    pushq %rbx
    pushq %r12
    pushq %r13
    pushq %r14
    pushq %r15
    subq $96, %rsp
    movq %rdi, %r12
    movq %rsi, %r13
    movq %rdx, %r14
    movq $-1, %r15
    cmpq $17, %r13
    jb .Lmarker_create_contract
    testq %r12, %r12
    jz .Lmarker_create_contract
    testq %r14, %r14
    jz .Lmarker_create_contract
    cmpl $0, 4(%r12)
    jne .Lmarker_create_contract
    leaq 16(%r12), %rbx
.Lmarker_create_step:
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
    call trnm_node_marker_create_step_hia_v1
    testl %eax, %eax
    jnz .Lmarker_create_contract
    cmpq $0, 72(%rsp)
    jne .Lmarker_create_contract
    movq 16(%rsp), %rax
    testq %rax, %rax
    jz .Lmarker_create_complete
    cmpq $1, %rax
    jne .Lmarker_create_contract
    cmpq $0, 24(%rsp)
    jne .Lmarker_create_contract
    cmpq $0, 32(%rsp)
    jne .Lmarker_create_contract
    cmpq $257, 40(%rsp)
    jne .Lmarker_create_contract
    cmpq $-100, 48(%rsp)
    jne .Lmarker_create_contract
    cmpq $655553, 56(%rsp)
    jne .Lmarker_create_contract
    cmpq $384, 64(%rsp)
    jne .Lmarker_create_contract
    cmpq $-1, %r15
    jne .Lmarker_create_contract
    cmpq $16, %r13
    jne .Lmarker_create_syscall
    cmpq $-4, 8(%rsp)
    jne .Lmarker_create_contract
.Lmarker_create_syscall:
    movq 40(%rsp), %rax
    movq 48(%rsp), %rdi
    movq %rbx, %rsi
    movq 56(%rsp), %rdx
    movq 64(%rsp), %r10
    syscall
    movq %rax, 8(%rsp)
    testq %rax, %rax
    js .Lmarker_create_returned
    cmpq $2147483647, %rax
    ja .Lmarker_create_contract
    movq %rax, %r15
.Lmarker_create_returned:
    movabsq $0x0000000131434d4e, %rax
    movq %rax, 0(%rsp)
    movq %rsp, %r12
    movl $16, %r13d
    jmp .Lmarker_create_step
.Lmarker_create_complete:
    cmpq $0, 40(%rsp)
    jne .Lmarker_create_contract
    cmpq $0, 48(%rsp)
    jne .Lmarker_create_contract
    cmpq $0, 56(%rsp)
    jne .Lmarker_create_contract
    cmpq $0, 64(%rsp)
    jne .Lmarker_create_contract
    movq 24(%rsp), %rax
    testq %rax, %rax
    jnz .Lmarker_create_error
    testq %r15, %r15
    js .Lmarker_create_contract
    cmpq $16, %r13
    jne .Lmarker_create_contract
    cmpq %r15, 8(%rsp)
    jne .Lmarker_create_contract
    cmpq %r15, 32(%rsp)
    jne .Lmarker_create_contract
    movq %r15, 0(%r14)
    movq $-1, %r15
    xorl %eax, %eax
    jmp .Lmarker_create_return
.Lmarker_create_error:
    cmpq $0, 32(%rsp)
    jne .Lmarker_create_contract
    cmpq $-1, %r15
    jne .Lmarker_create_contract
    cmpq $16, %r13
    je .Lmarker_create_kernel_error
    movabsq $0x100000002, %rdx
    cmpq %rdx, %rax
    jne .Lmarker_create_contract
    jmp .Lmarker_create_return
.Lmarker_create_kernel_error:
    cmpq $1, %rax
    jb .Lmarker_create_contract
    cmpq $4095, %rax
    ja .Lmarker_create_contract
    cmpq $4, %rax
    je .Lmarker_create_contract
    movq 8(%rsp), %rdx
    negq %rdx
    cmpq %rax, %rdx
    jne .Lmarker_create_contract
    jmp .Lmarker_create_return
.Lmarker_create_contract:
    testq %r15, %r15
    js .Lmarker_create_contract_status
    movq %r15, %rdi
    movq $-1, %r15
    movl $3, %eax
    syscall
.Lmarker_create_contract_status:
    movabsq $0x100000001, %rax
.Lmarker_create_return:
    addq $96, %rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    ret
.size trnm_node_marker_create_hia_v1,.-trnm_node_marker_create_hia_v1
.section .note.GNU-stack,"",@progbits
