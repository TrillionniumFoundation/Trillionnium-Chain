/* Linux GNU x86-64. HIA owns ancestry, mkdir and metadata decisions. */
.text
.hidden trnm_node_directory_create_all_step_hia_v1
.globl trnm_node_directory_create_all_hia_v1
.type trnm_node_directory_create_all_hia_v1,@function
trnm_node_directory_create_all_hia_v1:
    pushq %rbx
    pushq %r12
    pushq %r13
    pushq %r14
    pushq %r15
    subq $512, %rsp
    movq %rdi, %r12
    movq %rsi, %r13
    movq %rdx, %r14
    cmpq $97, %r13
    jb .Lmkdir_all_contract_unsaved
    testq %r12, %r12
    jz .Lmkdir_all_contract_unsaved
    testq %r14, %r14
    jz .Lmkdir_all_contract_unsaved
    cmpl $0, 4(%r12)
    jne .Lmkdir_all_contract_unsaved
    leaq 96(%r12), %rbx
    leaq -97(%r13), %r15
    movdqu 0(%r12), %xmm0
    movdqu 16(%r12), %xmm1
    movdqu 32(%r12), %xmm2
    movdqu 48(%r12), %xmm3
    movdqu 64(%r12), %xmm4
    movdqu 80(%r12), %xmm5
    movdqu %xmm0, 0(%rsp)
    movdqu %xmm1, 16(%rsp)
    movdqu %xmm2, 32(%rsp)
    movdqu %xmm3, 48(%rsp)
    movdqu %xmm4, 64(%rsp)
    movdqu %xmm5, 80(%rsp)
.Lmkdir_all_step:
    leaq 96(%rsp), %rdi
    movl $16, %ecx
    movabsq $0xacc0f17e5b30d269, %rax
    rep stosq
    movq %r12, %rdi
    movq %r13, %rsi
    leaq 96(%rsp), %rdx
    movl $128, %ecx
    leaq 512(%rsp), %r8
    xorl %r9d, %r9d
    call trnm_node_directory_create_all_step_hia_v1
    testl %eax, %eax
    jnz .Lmkdir_all_contract
    movq 96(%rsp), %rax
    cmpq $4, %rax
    ja .Lmkdir_all_contract
    cmpq %rax, 192(%rsp)
    jne .Lmkdir_all_contract
    cmpq $0, 200(%rsp)
    jne .Lmkdir_all_contract
    cmpq $0, 208(%rsp)
    jne .Lmkdir_all_contract
    cmpq $0, 216(%rsp)
    jne .Lmkdir_all_contract
    cmpq $2, 160(%rsp)
    ja .Lmkdir_all_contract
    testq %rax, %rax
    jz .Lmkdir_all_complete
    cmpq $0, 104(%rsp)
    jne .Lmkdir_all_contract
    cmpq $1, 112(%rsp)
    ja .Lmkdir_all_contract
    cmpq %r15, 120(%rsp)
    ja .Lmkdir_all_contract
    cmpq %r15, 128(%rsp)
    ja .Lmkdir_all_contract
    cmpq $0, 136(%rsp)
    je .Lmkdir_all_contract
    cmpq %r15, 136(%rsp)
    ja .Lmkdir_all_contract
    cmpq $1, %rax
    je .Lmkdir_all_validate_mkdir
    cmpq $17, 144(%rsp)
    jne .Lmkdir_all_contract
    cmpq $0, 176(%rsp)
    jne .Lmkdir_all_contract
    cmpq $4, %rax
    je .Lmkdir_all_validate_fallback
    cmpq $332, 168(%rsp)
    jne .Lmkdir_all_contract
    cmpq $4095, 184(%rsp)
    jne .Lmkdir_all_contract
    cmpq $2, %rax
    je .Lmkdir_all_validate_statx
    cmpq $1, 152(%rsp)
    jb .Lmkdir_all_contract
    cmpq $4095, 152(%rsp)
    ja .Lmkdir_all_contract
    jmp .Lmkdir_all_prepared
.Lmkdir_all_validate_statx:
    cmpq $0, 152(%rsp)
    jne .Lmkdir_all_contract
    jmp .Lmkdir_all_prepared
.Lmkdir_all_validate_fallback:
    cmpq $262, 168(%rsp)
    jne .Lmkdir_all_contract
    cmpq $0, 152(%rsp)
    jne .Lmkdir_all_contract
    cmpq $0, 184(%rsp)
    jne .Lmkdir_all_contract
    jmp .Lmkdir_all_prepared
.Lmkdir_all_validate_mkdir:
    cmpq $83, 168(%rsp)
    jne .Lmkdir_all_contract
    cmpq $511, 176(%rsp)
    jne .Lmkdir_all_contract
    cmpq $0, 144(%rsp)
    jne .Lmkdir_all_contract
    cmpq $0, 152(%rsp)
    jne .Lmkdir_all_contract
    cmpq $0, 184(%rsp)
    jne .Lmkdir_all_contract
.Lmkdir_all_prepared:
    movq 160(%rsp), %rax
    testq %rax, %rax
    jz .Lmkdir_all_header
    movb %al, (%r14)
.Lmkdir_all_header:
    movq 96(%rsp), %rax
    movl %eax, 4(%r12)
    movq 112(%rsp), %rax
    movq %rax, 8(%r12)
    movq 120(%rsp), %rax
    movq %rax, 16(%r12)
    movq 128(%rsp), %rax
    movq %rax, 24(%r12)
    movq 144(%rsp), %rax
    movq %rax, 64(%r12)
    movq 152(%rsp), %rax
    movq %rax, 72(%r12)
    movq $0, 48(%r12)
    movq $0, 56(%r12)
    leaq 224(%rsp), %rdi
    movl $32, %ecx
    xorl %eax, %eax
    rep stosq
    cmpl $3, 4(%r12)
    je .Lmkdir_all_probe
    movq 136(%rsp), %rcx
    movq %rcx, 488(%rsp)
    movzbl (%rbx,%rcx), %eax
    movq %rax, 480(%rsp)
    movb $0, (%rbx,%rcx)
    cmpl $1, 4(%r12)
    je .Lmkdir_all_mkdir
    cmpl $2, 4(%r12)
    je .Lmkdir_all_statx
    movl $262, %eax
    movq $-100, %rdi
    movq %rbx, %rsi
    leaq 224(%rsp), %rdx
    xorl %r10d, %r10d
    jmp .Lmkdir_all_syscall
.Lmkdir_all_mkdir:
    movl $83, %eax
    movq %rbx, %rdi
    movl $511, %esi
    jmp .Lmkdir_all_syscall
.Lmkdir_all_statx:
    movl $332, %eax
    movq $-100, %rdi
    movq %rbx, %rsi
    xorl %edx, %edx
    movl $4095, %r10d
    leaq 224(%rsp), %r8
    jmp .Lmkdir_all_syscall
.Lmkdir_all_probe:
    movl $332, %eax
    xorl %edi, %edi
    xorl %esi, %esi
    xorl %edx, %edx
    movl $4095, %r10d
    xorl %r8d, %r8d
.Lmkdir_all_syscall:
    syscall
    movq %rax, 48(%r12)
    cmpl $3, 4(%r12)
    je .Lmkdir_all_step
    movq 488(%rsp), %rcx
    movq 480(%rsp), %rax
    movb %al, (%rbx,%rcx)
    movzbl (%r14), %eax
    movq %rax, 40(%r12)
    cmpl $1, 4(%r12)
    je .Lmkdir_all_mkdir_observed
    cmpq $0, 48(%r12)
    jne .Lmkdir_all_step
    cmpl $2, 4(%r12)
    je .Lmkdir_all_statx_observed
    movl 248(%rsp), %eax
    movq %rax, 56(%r12)
    jmp .Lmkdir_all_step
.Lmkdir_all_statx_observed:
    movzwl 252(%rsp), %eax
    movq %rax, 56(%r12)
    jmp .Lmkdir_all_step
.Lmkdir_all_mkdir_observed:
    movq %rax, 32(%r12)
    jmp .Lmkdir_all_step
.Lmkdir_all_complete:
    cmpq $0, 112(%rsp)
    jne .Lmkdir_all_contract
    cmpq $0, 120(%rsp)
    jne .Lmkdir_all_contract
    cmpq $0, 128(%rsp)
    jne .Lmkdir_all_contract
    cmpq $0, 136(%rsp)
    jne .Lmkdir_all_contract
    cmpq $0, 144(%rsp)
    jne .Lmkdir_all_contract
    cmpq $0, 152(%rsp)
    jne .Lmkdir_all_contract
    cmpq $0, 168(%rsp)
    jne .Lmkdir_all_contract
    cmpq $0, 176(%rsp)
    jne .Lmkdir_all_contract
    cmpq $0, 184(%rsp)
    jne .Lmkdir_all_contract
    movq 104(%rsp), %rax
    testq %rax, %rax
    jz .Lmkdir_all_complete_cache
    movabsq $0x100000002, %rdx
    cmpq %rdx, %rax
    je .Lmkdir_all_nul
    cmpl $0, 4(%r12)
    je .Lmkdir_all_contract
    cmpq $1, %rax
    jb .Lmkdir_all_contract
    cmpq $4095, %rax
    ja .Lmkdir_all_contract
    jmp .Lmkdir_all_complete_cache
.Lmkdir_all_nul:
    cmpl $0, 4(%r12)
    jne .Lmkdir_all_contract
.Lmkdir_all_complete_cache:
    movq 160(%rsp), %rdx
    testq %rdx, %rdx
    jz .Lmkdir_all_restore
    movb %dl, (%r14)
    jmp .Lmkdir_all_restore
.Lmkdir_all_contract:
    movabsq $0x100000001, %rax
.Lmkdir_all_restore:
    movdqu 0(%rsp), %xmm0
    movdqu 16(%rsp), %xmm1
    movdqu 32(%rsp), %xmm2
    movdqu 48(%rsp), %xmm3
    movdqu 64(%rsp), %xmm4
    movdqu 80(%rsp), %xmm5
    movdqu %xmm0, 0(%r12)
    movdqu %xmm1, 16(%r12)
    movdqu %xmm2, 32(%r12)
    movdqu %xmm3, 48(%r12)
    movdqu %xmm4, 64(%r12)
    movdqu %xmm5, 80(%r12)
    jmp .Lmkdir_all_return
.Lmkdir_all_contract_unsaved:
    movabsq $0x100000001, %rax
.Lmkdir_all_return:
    addq $512, %rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    ret
.size trnm_node_directory_create_all_hia_v1,.-trnm_node_directory_create_all_hia_v1
.section .note.GNU-stack,"",@progbits
