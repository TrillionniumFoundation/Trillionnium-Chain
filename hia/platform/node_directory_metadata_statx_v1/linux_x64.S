/* Linux x86-64 directory snapshot: immutable path, atomic cache, five u64 fields.
 * Public fields are mode, nlink, dev, ino and HIA kind (0 other/1 dir/2 symlink).
 * Every request and result is validated before its cache update or publication.
 */
.text
.hidden trnm_node_directory_metadata_statx_step_hia_v1
.globl trnm_node_directory_metadata_statx_hia_v1
.type trnm_node_directory_metadata_statx_hia_v1,@function
trnm_node_directory_metadata_statx_hia_v1:
    pushq %rbx
    pushq %r12
    pushq %r13
    pushq %r14
    pushq %r15
    subq $368, %rsp
    movq %rdi, %r14
    movq %rsi, %r15
    movq %rdx, %r13
    movq %rcx, %r12
    cmpq $33, %r15
    jb .Ldirectory_metadata_contract
    cmpl $0, 4(%r14)
    jne .Ldirectory_metadata_contract
    leaq 32(%r14), %rbx
    movq %rsp, %rdi
    movl $36, %ecx
    xorl %eax, %eax
    rep stosq
    movdqu 0(%r14), %xmm0
    movdqu 16(%r14), %xmm1
    movdqu %xmm0, 0(%rsp)
    movdqu %xmm1, 16(%rsp)
.Ldirectory_metadata_step:
    movq %r14, %rdi
    movq %r15, %rsi
    leaq 288(%rsp), %rdx
    movl $80, %ecx
    leaq 368(%rsp), %r8
    xorl %r9d, %r9d
    call trnm_node_directory_metadata_statx_step_hia_v1
    movq %rsp, %r14
    movl $288, %r15d
    testl %eax, %eax
    jnz .Ldirectory_metadata_contract
    movq 288(%rsp), %rax
    cmpq %rax, 352(%rsp)
    jne .Ldirectory_metadata_contract
    cmpq $3, %rax
    ja .Ldirectory_metadata_contract
    cmpq $2, 360(%rsp)
    ja .Ldirectory_metadata_contract
    cmpq $2, 296(%rsp)
    ja .Ldirectory_metadata_contract
    testq %rax, %rax
    jz .Ldirectory_metadata_validate_done
    cmpq $0, 320(%rsp)
    jne .Ldirectory_metadata_contract
    cmpq $0, 328(%rsp)
    jne .Ldirectory_metadata_contract
    cmpq $0, 336(%rsp)
    jne .Ldirectory_metadata_contract
    cmpq $0, 344(%rsp)
    jne .Ldirectory_metadata_contract
    cmpq $0, 360(%rsp)
    jne .Ldirectory_metadata_contract
    cmpq $3, %rax
    je .Ldirectory_metadata_validate_fstat
    cmpq $332, 304(%rsp)
    jne .Ldirectory_metadata_contract
    cmpq $0, 296(%rsp)
    jne .Ldirectory_metadata_contract
    cmpq $2, %rax
    je .Ldirectory_metadata_validate_probe
    cmpq $0, 312(%rsp)
    jne .Ldirectory_metadata_contract
    jmp .Ldirectory_metadata_cache
.Ldirectory_metadata_validate_probe:
    cmpq $1, 312(%rsp)
    jb .Ldirectory_metadata_contract
    cmpq $4095, 312(%rsp)
    ja .Ldirectory_metadata_contract
    jmp .Ldirectory_metadata_cache
.Ldirectory_metadata_validate_fstat:
    cmpq $262, 304(%rsp)
    jne .Ldirectory_metadata_contract
    cmpq $0, 312(%rsp)
    jne .Ldirectory_metadata_contract
    cmpq $1, 296(%rsp)
    je .Ldirectory_metadata_contract
    jmp .Ldirectory_metadata_cache
.Ldirectory_metadata_validate_done:
    cmpq $0, 304(%rsp)
    jne .Ldirectory_metadata_contract
    cmpq $2, 296(%rsp)
    je .Ldirectory_metadata_contract
    movq 312(%rsp), %rax
    testq %rax, %rax
    jnz .Ldirectory_metadata_validate_error
    movq 320(%rsp), %rax
    shrq $32, %rax
    jnz .Ldirectory_metadata_contract
    jmp .Ldirectory_metadata_cache
.Ldirectory_metadata_validate_error:
    cmpq $4095, %rax
    jbe .Ldirectory_metadata_error_fields
    movabsq $0x100000002, %rdx
    cmpq %rdx, %rax
    jne .Ldirectory_metadata_contract
    cmpq $0, 296(%rsp)
    jne .Ldirectory_metadata_contract
.Ldirectory_metadata_error_fields:
    cmpq $0, 320(%rsp)
    jne .Ldirectory_metadata_contract
    cmpq $0, 328(%rsp)
    jne .Ldirectory_metadata_contract
    cmpq $0, 336(%rsp)
    jne .Ldirectory_metadata_contract
    cmpq $0, 344(%rsp)
    jne .Ldirectory_metadata_contract
    cmpq $0, 360(%rsp)
    jne .Ldirectory_metadata_contract
.Ldirectory_metadata_cache:
    movq 296(%rsp), %rax
    testq %rax, %rax
    jz .Ldirectory_metadata_dispatch
    movb %al, (%r13)
.Ldirectory_metadata_dispatch:
    movq 288(%rsp), %rax
    testq %rax, %rax
    jz .Ldirectory_metadata_done
    cmpq $1, %rax
    je .Ldirectory_metadata_statx
    cmpq $2, %rax
    je .Ldirectory_metadata_probe
    leaq 32(%rsp), %rdi
    movl $18, %ecx
    xorl %eax, %eax
    rep stosq
    movl $262, %eax
    movq $-100, %rdi
    movq %rbx, %rsi
    leaq 32(%rsp), %rdx
    movl $256, %r10d
    syscall
    movq %rax, 16(%rsp)
    movl $3, 4(%rsp)
    jmp .Ldirectory_metadata_step
.Ldirectory_metadata_statx:
    movl $332, %eax
    movq $-100, %rdi
    movq %rbx, %rsi
    movl $256, %edx
    movl $4095, %r10d
    leaq 32(%rsp), %r8
    syscall
    movq %rax, 16(%rsp)
    movzbl (%r13), %eax
    movl %eax, 12(%rsp)
    movl $1, 4(%rsp)
    jmp .Ldirectory_metadata_step
.Ldirectory_metadata_probe:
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
    jmp .Ldirectory_metadata_step
.Ldirectory_metadata_done:
    movq 312(%rsp), %rax
    testq %rax, %rax
    jnz .Ldirectory_metadata_return
    movq 320(%rsp), %rax
    movq %rax, 0(%r12)
    movq 328(%rsp), %rax
    movq %rax, 8(%r12)
    movq 336(%rsp), %rax
    movq %rax, 16(%r12)
    movq 344(%rsp), %rax
    movq %rax, 24(%r12)
    movq 360(%rsp), %rax
    movq %rax, 32(%r12)
    xorl %eax, %eax
    jmp .Ldirectory_metadata_return
.Ldirectory_metadata_contract:
    movabsq $0x100000001, %rax
.Ldirectory_metadata_return:
    addq $368, %rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    ret
.size trnm_node_directory_metadata_statx_hia_v1,.-trnm_node_directory_metadata_statx_hia_v1
.section .note.GNU-stack,"",@progbits
