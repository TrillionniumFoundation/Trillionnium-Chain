/* Linux x86-64: borrowed fd, caller-owned atomic cache, two output words: full device and inode. */
.text
.hidden trnm_node_owner_metadata_statx_step_hia_v1
.globl trnm_node_owner_metadata_statx_hia_v1
.type trnm_node_owner_metadata_statx_hia_v1,@function
trnm_node_owner_metadata_statx_hia_v1:
    pushq %rbx
    pushq %r12
    pushq %r13
    subq $352, %rsp
    movslq %edi, %rbx
    movq %rdx, %r12
    movq %rsi, %r13
    movq %rsp, %rdi
    movl $36, %ecx
    xorl %eax, %eax
    rep stosq
    movl $0x3154534e, 0(%rsp)
    movzbl (%r13), %eax
    movl %eax, 8(%rsp)
    movl %eax, 12(%rsp)
.Lmetadata_statx_step:
    movq %rsp, %rdi
    movl $288, %esi
    leaq 288(%rsp), %rdx
    movl $64, %ecx
    leaq 352(%rsp), %r8
    xorl %r9d, %r9d
    call trnm_node_owner_metadata_statx_step_hia_v1
    testl %eax, %eax
    jnz .Lmetadata_statx_contract
    cmpq $0, 344(%rsp)
    jne .Lmetadata_statx_contract
    movq 288(%rsp), %rax
    cmpq %rax, 336(%rsp)
    jne .Lmetadata_statx_contract
    cmpq $3, %rax
    ja .Lmetadata_statx_contract
    movq 296(%rsp), %rax
    testq %rax, %rax
    jz .Lmetadata_statx_dispatch
    cmpq $2, %rax
    ja .Lmetadata_statx_contract
    movb %al, (%r13)
.Lmetadata_statx_dispatch:
    movq 288(%rsp), %rax
    testq %rax, %rax
    jz .Lmetadata_statx_done
    cmpq $1, %rax
    je .Lmetadata_statx_call
    cmpq $2, %rax
    je .Lmetadata_statx_probe
    cmpq $5, 304(%rsp)
    jne .Lmetadata_statx_contract
    leaq 32(%rsp), %rdi
    movl $18, %ecx
    xorl %eax, %eax
    rep stosq
    movl $5, %eax
    movq %rbx, %rdi
    leaq 32(%rsp), %rsi
    syscall
    movq %rax, 16(%rsp)
    movl $3, 4(%rsp)
    jmp .Lmetadata_statx_step
.Lmetadata_statx_call:
    cmpq $332, 304(%rsp)
    jne .Lmetadata_statx_contract
    movl $332, %eax
    movq %rbx, %rdi
    leaq 24(%rsp), %rsi
    movl $4096, %edx
    movl $4095, %r10d
    leaq 32(%rsp), %r8
    syscall
    movq %rax, 16(%rsp)
    movzbl (%r13), %eax
    movl %eax, 12(%rsp)
    movl $1, 4(%rsp)
    jmp .Lmetadata_statx_step
.Lmetadata_statx_probe:
    cmpq $332, 304(%rsp)
    jne .Lmetadata_statx_contract
    movq 312(%rsp), %rax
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
    jmp .Lmetadata_statx_step
.Lmetadata_statx_done:
    cmpq $0, 304(%rsp)
    jne .Lmetadata_statx_contract
    movq 312(%rsp), %rax
    testq %rax, %rax
    jnz .Lmetadata_statx_return
    movq 320(%rsp), %rax
    movq %rax, 0(%r12)
    movq 328(%rsp), %rax
    movq %rax, 8(%r12)
    xorl %eax, %eax
    jmp .Lmetadata_statx_return
.Lmetadata_statx_contract:
    movabsq $0x100000001, %rax
.Lmetadata_statx_return:
    addq $352, %rsp
    popq %r13
    popq %r12
    popq %rbx
    ret
.size trnm_node_owner_metadata_statx_hia_v1,.-trnm_node_owner_metadata_statx_hia_v1
.section .note.GNU-stack,"",@progbits
