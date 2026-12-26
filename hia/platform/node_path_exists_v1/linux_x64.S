/* Linux x86-64: follows symlinks; HIA owns all filesystem-error-to-false decisions. */
.text
.hidden trnm_node_path_exists_step_hia_v1
.globl trnm_node_path_exists_hia_v1
.type trnm_node_path_exists_hia_v1,@function
trnm_node_path_exists_hia_v1:
    pushq %rbx
    pushq %r12
    pushq %r13
    pushq %r14
    pushq %r15
    subq $352, %rsp
    movq %rdi, %r14
    movq %rsi, %r15
    movq %rdx, %r13
    movq %rcx, %r12
    cmpq $33, %r15
    jb .Lpath_exists_contract
    cmpl $0, 4(%r14)
    jne .Lpath_exists_contract
    leaq 32(%r14), %rbx
    movq %rsp, %rdi
    movl $36, %ecx
    xorl %eax, %eax
    rep stosq
    movdqu 0(%r14), %xmm0
    movdqu 16(%r14), %xmm1
    movdqu %xmm0, 0(%rsp)
    movdqu %xmm1, 16(%rsp)
.Lpath_exists_step:
    movq %r14, %rdi
    movq %r15, %rsi
    leaq 288(%rsp), %rdx
    movl $64, %ecx
    leaq 352(%rsp), %r8
    xorl %r9d, %r9d
    call trnm_node_path_exists_step_hia_v1
    movq %rsp, %r14
    movl $288, %r15d
    testl %eax, %eax
    jnz .Lpath_exists_contract
    movq 288(%rsp), %rax
    cmpq %rax, 336(%rsp)
    jne .Lpath_exists_contract
    cmpq $3, %rax
    ja .Lpath_exists_contract
    cmpq $1, 320(%rsp)
    ja .Lpath_exists_contract
    cmpq $0, 328(%rsp)
    jne .Lpath_exists_contract
    cmpq $0, 344(%rsp)
    jne .Lpath_exists_contract
    testq %rax, %rax
    jz .Lpath_exists_cache
    cmpq $0, 320(%rsp)
    jne .Lpath_exists_contract
.Lpath_exists_cache:
    movq 296(%rsp), %rax
    testq %rax, %rax
    jz .Lpath_exists_dispatch
    cmpq $2, %rax
    ja .Lpath_exists_contract
    movb %al, (%r13)
.Lpath_exists_dispatch:
    movq 288(%rsp), %rax
    testq %rax, %rax
    jz .Lpath_exists_done
    cmpq $1, %rax
    je .Lpath_exists_statx
    cmpq $2, %rax
    je .Lpath_exists_probe
    cmpq $262, 304(%rsp)
    jne .Lpath_exists_contract
    cmpq $0, 312(%rsp)
    jne .Lpath_exists_contract
    leaq 32(%rsp), %rdi
    movl $18, %ecx
    xorl %eax, %eax
    rep stosq
    movl $262, %eax
    movq $-100, %rdi
    movq %rbx, %rsi
    leaq 32(%rsp), %rdx
    xorl %r10d, %r10d
    syscall
    movq %rax, 16(%rsp)
    movl $3, 4(%rsp)
    jmp .Lpath_exists_step
.Lpath_exists_statx:
    cmpq $332, 304(%rsp)
    jne .Lpath_exists_contract
    cmpq $0, 312(%rsp)
    jne .Lpath_exists_contract
    movl $332, %eax
    movq $-100, %rdi
    movq %rbx, %rsi
    xorl %edx, %edx
    movl $4095, %r10d
    leaq 32(%rsp), %r8
    syscall
    movq %rax, 16(%rsp)
    movzbl (%r13), %eax
    movl %eax, 12(%rsp)
    movl $1, 4(%rsp)
    jmp .Lpath_exists_step
.Lpath_exists_probe:
    cmpq $332, 304(%rsp)
    jne .Lpath_exists_contract
    movq 312(%rsp), %rax
    testq %rax, %rax
    jz .Lpath_exists_contract
    cmpq $4095, %rax
    ja .Lpath_exists_contract
    movq %rax, 24(%rsp)
    movl $332, %eax
    xorl %edi, %edi
    xorl %esi, %esi
    xorl %edx, %edx
    movl $4095, %r10d
    xorl %r8d, %r8d
    syscall
    movq %rax, 16(%rsp)
    movl $2, 4(%rsp)
    jmp .Lpath_exists_step
.Lpath_exists_done:
    cmpq $0, 304(%rsp)
    jne .Lpath_exists_contract
    cmpq $0, 312(%rsp)
    jne .Lpath_exists_contract
    movq 320(%rsp), %rax
    movq %rax, 0(%r12)
    xorl %eax, %eax
    jmp .Lpath_exists_return
.Lpath_exists_contract:
    movabsq $0x100000001, %rax
.Lpath_exists_return:
    addq $352, %rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    ret
.size trnm_node_path_exists_hia_v1,.-trnm_node_path_exists_hia_v1
.section .note.GNU-stack,"",@progbits
