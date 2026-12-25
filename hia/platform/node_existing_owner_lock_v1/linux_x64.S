/* Linux x86-64 existing owner.lock: no creation, one flock, one File transfer. */
.text
.hidden trnm_node_existing_owner_lock_step_hia_v1
.globl trnm_node_existing_owner_lock_hia_v1
.type trnm_node_existing_owner_lock_hia_v1,@function
trnm_node_existing_owner_lock_hia_v1:
    pushq %rbx
    pushq %r12
    pushq %r13
    pushq %r14
    pushq %r15
    subq $112, %rsp
    movq %rdi, %r12
    movq %rsi, %r13
    movq %rdx, %r14
    movq $-1, %r15
    movq $0, 24(%rsp)
    cmpq $25, %r13
    jb .Lexisting_owner_lock_contract
    testq %r12, %r12
    jz .Lexisting_owner_lock_contract
    testq %r14, %r14
    jz .Lexisting_owner_lock_contract
    cmpl $0, 4(%r12)
    jne .Lexisting_owner_lock_contract
    leaq 24(%r12), %rbx
.Lexisting_owner_lock_step:
    leaq 32(%rsp), %rdi
    movl $8, %ecx
    movabsq $0xacc0f17e5b30d269, %rax
    rep stosq
    movq %r12, %rdi
    movq %r13, %rsi
    leaq 32(%rsp), %rdx
    movl $64, %ecx
    leaq 96(%rsp), %r8
    xorl %r9d, %r9d
    call trnm_node_existing_owner_lock_step_hia_v1
    testl %eax, %eax
    jnz .Lexisting_owner_lock_contract
    cmpq $0, 88(%rsp)
    jne .Lexisting_owner_lock_contract
    movq 32(%rsp), %rax
    testq %rax, %rax
    jz .Lexisting_owner_lock_complete
    cmpq $1, %rax
    je .Lexisting_owner_lock_open_action
    cmpq $2, %rax
    je .Lexisting_owner_lock_flock_action
    jmp .Lexisting_owner_lock_contract
.Lexisting_owner_lock_open_action:
    cmpq $0, 40(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq $0, 48(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq $257, 56(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq $-100, 64(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq $655362, 72(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq $384, 80(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq $-1, %r15
    jne .Lexisting_owner_lock_contract
    cmpq $0, 24(%rsp)
    je .Lexisting_owner_lock_open_syscall
    cmpq $1, 24(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq %rsp, %r12
    jne .Lexisting_owner_lock_contract
    cmpq $24, %r13
    jne .Lexisting_owner_lock_contract
    movabsq $0x00000001314c454e, %rax
    cmpq %rax, 0(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq $0, 16(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq $-4, 8(%rsp)
    jne .Lexisting_owner_lock_contract
.Lexisting_owner_lock_open_syscall:
    movq 56(%rsp), %rax
    movq 64(%rsp), %rdi
    movq %rbx, %rsi
    movq 72(%rsp), %rdx
    movq 80(%rsp), %r10
    syscall
    movq %rax, 8(%rsp)
    testq %rax, %rax
    js .Lexisting_owner_lock_open_returned
    cmpq $2147483647, %rax
    ja .Lexisting_owner_lock_contract
    movq %rax, %r15
.Lexisting_owner_lock_open_returned:
    movabsq $0x00000001314c454e, %rax
    movq %rax, 0(%rsp)
    movq $0, 16(%rsp)
    movq $1, 24(%rsp)
    movq %rsp, %r12
    movl $24, %r13d
    jmp .Lexisting_owner_lock_step
.Lexisting_owner_lock_flock_action:
    testq %r15, %r15
    js .Lexisting_owner_lock_contract
    cmpq $1, 24(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq %rsp, %r12
    jne .Lexisting_owner_lock_contract
    cmpq $24, %r13
    jne .Lexisting_owner_lock_contract
    movabsq $0x00000001314c454e, %rax
    cmpq %rax, 0(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq %r15, 8(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq $0, 16(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq $0, 40(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq %r15, 48(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq $73, 56(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq %r15, 64(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq $6, 72(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq $0, 80(%rsp)
    jne .Lexisting_owner_lock_contract
    movq 56(%rsp), %rax
    movq %r15, %rdi
    movq 72(%rsp), %rsi
    syscall
    movq %rax, 8(%rsp)
    movabsq $0x00000002314c454e, %rax
    movq %rax, 0(%rsp)
    movq %r15, 16(%rsp)
    movq $2, 24(%rsp)
    jmp .Lexisting_owner_lock_step
.Lexisting_owner_lock_complete:
    cmpq $0, 56(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq $0, 64(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq $0, 72(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq $0, 80(%rsp)
    jne .Lexisting_owner_lock_contract
    movq 40(%rsp), %rax
    testq %rax, %rax
    jnz .Lexisting_owner_lock_error
    testq %r15, %r15
    js .Lexisting_owner_lock_contract
    cmpq $2, 24(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq %rsp, %r12
    jne .Lexisting_owner_lock_contract
    cmpq $24, %r13
    jne .Lexisting_owner_lock_contract
    movabsq $0x00000002314c454e, %rax
    cmpq %rax, 0(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq $0, 8(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq %r15, 16(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq %r15, 48(%rsp)
    jne .Lexisting_owner_lock_contract
    movq %r15, 0(%r14)
    movq $-1, %r15
    xorl %eax, %eax
    jmp .Lexisting_owner_lock_return
.Lexisting_owner_lock_error:
    cmpq $0, 48(%rsp)
    jne .Lexisting_owner_lock_contract
    movabsq $0x100000003, %rdx
    cmpq %rdx, %rax
    je .Lexisting_owner_lock_busy
    cmpq $-1, %r15
    jne .Lexisting_owner_lock_contract
    movabsq $0x100000002, %rdx
    cmpq %rdx, %rax
    je .Lexisting_owner_lock_nul
    cmpq $1, 24(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq %rsp, %r12
    jne .Lexisting_owner_lock_contract
    cmpq $24, %r13
    jne .Lexisting_owner_lock_contract
    movabsq $0x00000001314c454e, %rdx
    cmpq %rdx, 0(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq $0, 16(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq $1, %rax
    jb .Lexisting_owner_lock_contract
    cmpq $4095, %rax
    ja .Lexisting_owner_lock_contract
    cmpq $4, %rax
    je .Lexisting_owner_lock_contract
    movq 8(%rsp), %rdx
    negq %rdx
    cmpq %rax, %rdx
    jne .Lexisting_owner_lock_contract
    jmp .Lexisting_owner_lock_return
.Lexisting_owner_lock_nul:
    cmpq $0, 24(%rsp)
    jne .Lexisting_owner_lock_contract
    jmp .Lexisting_owner_lock_return
.Lexisting_owner_lock_busy:
    testq %r15, %r15
    js .Lexisting_owner_lock_contract
    cmpq $2, 24(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq %rsp, %r12
    jne .Lexisting_owner_lock_contract
    cmpq $24, %r13
    jne .Lexisting_owner_lock_contract
    movabsq $0x00000002314c454e, %rdx
    cmpq %rdx, 0(%rsp)
    jne .Lexisting_owner_lock_contract
    cmpq %r15, 16(%rsp)
    jne .Lexisting_owner_lock_contract
    movq 8(%rsp), %rdx
    negq %rdx
    cmpq $1, %rdx
    jb .Lexisting_owner_lock_contract
    cmpq $4095, %rdx
    ja .Lexisting_owner_lock_contract
    jmp .Lexisting_owner_lock_failure_return
.Lexisting_owner_lock_contract:
    movabsq $0x100000001, %rax
.Lexisting_owner_lock_failure_return:
    testq %r15, %r15
    js .Lexisting_owner_lock_return
    movq %rax, %rbx
    movq %r15, %rdi
    movq $-1, %r15
    movl $3, %eax
    syscall
    movq %rbx, %rax
.Lexisting_owner_lock_return:
    addq $112, %rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    ret
.size trnm_node_existing_owner_lock_hia_v1,.-trnm_node_existing_owner_lock_hia_v1
.section .note.GNU-stack,"",@progbits
