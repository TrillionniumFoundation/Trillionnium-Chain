/* Hand-authored Linux x86-64 SysV transport for the v9 read-only historical
 * owner. HIA alone decides requests, full-history admission, projection, and
 * publication. No C compiler produces this instruction stream.
 *
 * One calloc allocation, exact seven-array byte layout:
 * state 0/65536; work 65536/1328; snapshot 66864/1048576;
 * leaf_work 1115440/1328; leaf_input 1116768/544;
 * response 1117312/16408; source 1133720/684; total 1134404.
 *
 * Callee-saved registers: r12 buffers, r13 provider, r14 caller output,
 * r15 caller capacity, rbp captured input length, rbx primary status.
 * Stack: 0 original input; 8 leaf raw pointer; 16 leaf raw length;
 * 24 original phase; 32 original opcode; 40 original request width;
 * 48 remaining native leaf invocations; 56/64 reserved.
 * Six pushes plus 72 bytes leave rsp 16-byte aligned at every call.
 */
.text
.hidden trnm_generation_readback_owner_v9_step
.hidden trnm_generation_readback_owner_v9_snapshot
.hidden trnm_task_provider_new
.hidden trnm_task_provider
.hidden trnm_task_provider_reset
.hidden trnm_task_provider_free
.ifdef TRNM_GENERATION_READBACK_V9_OBSERVED
.hidden trnm_generation_owner_v3_observe
.endif

.globl trnm_generation_sqlite_readback_owner_v9
.type trnm_generation_sqlite_readback_owner_v9,@function
trnm_generation_sqlite_readback_owner_v9:
    cld
    testq %rdi, %rdi
    jz .Lg9_input100
    testq %rsi, %rsi
    jz .Lg9_input100
    cmpq $684, %rsi
    ja .Lg9_input100
    testq %rdx, %rdx
    jz .Lg9_input102
    cmpq $720, %rcx
    jb .Lg9_input102
    movq %rdi, %r8
    addq %rsi, %r8
    jc .Lg9_input100
    movq %rcx, %r9
    cmpq $6221, %r9
    jbe .Lg9_out_extent
    movl $6221, %r9d
.Lg9_out_extent:
    movq %rdx, %r10
    addq %r9, %r10
    jc .Lg9_input100
    cmpq %r10, %rdi
    jae .Lg9_allocate
    cmpq %r8, %rdx
    jb .Lg9_input100

.Lg9_allocate:
    pushq %rbp
    pushq %rbx
    pushq %r12
    pushq %r13
    pushq %r14
    pushq %r15
    subq $72, %rsp
    movq %rdi, 0(%rsp)
    movq %rsi, %rbp
    movq %rdx, %r14
    movq %rcx, %r15
    xorl %r13d, %r13d
    movl $1, %edi
    movl $1134404, %esi
    call calloc@PLT
    testq %rax, %rax
    jz .Lg9_no_allocation
    movq %rax, %r12
    leaq 1133720(%r12), %rdi
    movq 0(%rsp), %rsi
    movq %rbp, %rdx
    call memcpy@PLT
    call trnm_task_provider_new@PLT
    movq %rax, %r13
    movl $104, %ebx
    testq %r13, %r13
    jz .Lg9_erase
    movl $107, %ebx

    /* First and only initial coordinator call uses the captured request. */
    leaq 1133720(%r12), %rdi
    movq %rbp, %rsi
    movq %r12, %rdx
    movl $65536, %ecx
    leaq 65536(%r12), %r8
    movl $1328, %r9d
    call trnm_generation_readback_owner_v9_step@PLT
    movq %rax, %rdx
    shrq $32, %rdx
    jnz .Lg9_mechanical
    cmpq $198, %rax
    jne .Lg9_terminal

    /* Only the single read-only snapshot action can suspend this stage. */
    cmpq $1, 0(%r12)
    jne .Lg9_mechanical
    cmpq $1, 8(%r12)
    jne .Lg9_mechanical
    cmpq $0, 24(%r12)
    jne .Lg9_mechanical
    movq 16(%r12), %rdx
    cmpq $33, %rdx
    jb .Lg9_mechanical
    cmpq $544, %rdx
    ja .Lg9_mechanical
    movq %rdx, 16(%rsp)
    leaq 1116768(%r12), %rdi
    movq %rdi, 8(%rsp)
    leaq 4096(%r12), %rsi
    call memcpy@PLT
    leaq 66864(%r12), %rdi
    xorl %esi, %esi
    movl $1048576, %edx
    call memset@PLT
    leaq 1115440(%r12), %rdi
    xorl %esi, %esi
    movl $1328, %edx
    call memset@PLT
    movq $196640, 48(%rsp)

.Lg9_snapshot_loop:
    cmpq $0, 48(%rsp)
    je .Lg9_mechanical
    decq 48(%rsp)
    movq 8(%rsp), %rdi
    movq 16(%rsp), %rsi
    leaq 66864(%r12), %rdx
    movl $1048576, %ecx
    leaq 1115440(%r12), %r8
    movl $1328, %r9d
    call trnm_generation_readback_owner_v9_snapshot@PLT
    movq %rax, %rdx
    shrq $32, %rdx
    jnz .Lg9_mechanical
    cmpq $198, %rax
    je .Lg9_snapshot_pending

    /* Preserve the actual zero-extended HIA terminal code, including refusal.
     * Successful transport does not turn that code into success. */
    movq %rax, 67112(%r12)
    leaq 66864(%r12), %rdi
    movl $1048576, %esi
    movq %r12, %rdx
    movl $65536, %ecx
    leaq 65536(%r12), %r8
    movl $1328, %r9d
    call trnm_generation_readback_owner_v9_step@PLT
    movq %rax, %rdx
    shrq $32, %rdx
    jnz .Lg9_mechanical
    cmpq $198, %rax
    je .Lg9_mechanical
    jmp .Lg9_terminal

.Lg9_snapshot_pending:
    cmpq $0, 66888(%r12)
    jne .Lg9_mechanical
    movq 66864(%r12), %rax
    movq %rax, 24(%rsp)
    movq 66872(%r12), %rax
    movq %rax, 32(%rsp)
    movq 66880(%r12), %rdx
    movq %rdx, 40(%rsp)
    cmpq $8, %rdx
    jb .Lg9_mechanical
    cmpq $1544, %rdx
    ja .Lg9_mechanical
    cmpq $2, %rax
    je .Lg9_provider_call
    cmpq $3, %rax
    je .Lg9_provider_call
    cmpq $5, %rax
    je .Lg9_provider_call
    cmpq $7, %rax
    je .Lg9_provider_call
    cmpq $8, %rax
    je .Lg9_provider_call
    cmpq $9, %rax
    je .Lg9_provider_call
    cmpq $15, %rax
    jne .Lg9_mechanical

.Lg9_provider_call:
    movq %r13, %rdi
    movq 32(%rsp), %rsi
    leaq 67120(%r12), %rdx
    movq 40(%rsp), %rcx
    leaq 1117312(%r12), %r8
    movl $16408, %r9d
    call trnm_task_provider@PLT
    cmpq $24, %rax
    jb .Lg9_mechanical
    cmpq $16408, %rax
    ja .Lg9_mechanical
    movq %rax, 16(%rsp)
.ifdef TRNM_GENERATION_READBACK_V9_OBSERVED
    movl $1, %edi
    movq 24(%rsp), %rsi
    movq 32(%rsp), %rdx
    movq 16(%rsp), %rcx
    leaq 1117312(%r12), %r8
    call trnm_generation_owner_v3_observe@PLT
.endif
    leaq 1117312(%r12), %rax
    movq %rax, 8(%rsp)
    jmp .Lg9_snapshot_loop

.Lg9_terminal:
    movq %rax, %rbx
    testq %rbx, %rbx
    jnz .Lg9_terminal_error
    cmpq $2, 0(%r12)
    jne .Lg9_mechanical
    movq 24(%r12), %rax
    cmpq $720, %rax
    jb .Lg9_mechanical
    cmpq $6221, %rax
    ja .Lg9_mechanical
    jmp .Lg9_cleanup
.Lg9_terminal_error:
    cmpq $0, 24(%r12)
    je .Lg9_cleanup
.Lg9_mechanical:
    movl $107, %ebx

.Lg9_cleanup:
    /* Every obtained provider is reset once and freed once. Reset failure
     * replaces only primary success or complete-history unknown-record. */
    movq %r13, %rdi
    call trnm_task_provider_reset@PLT
    testq %rax, %rax
    jz .Lg9_provider_free
    testq %rbx, %rbx
    jz .Lg9_cleanup_refusal
    cmpq $108, %rbx
    jne .Lg9_provider_free
.Lg9_cleanup_refusal:
    movl $107, %ebx
.Lg9_provider_free:
    movq %r13, %rdi
    call trnm_task_provider_free@PLT

    /* Public output is untouched until physical cleanup has completed. */
    testq %rbx, %rbx
    jnz .Lg9_erase
    movq 24(%r12), %rdx
    cmpq %r15, %rdx
    ja .Lg9_capacity_refusal
    movq %r14, %rdi
    leaq 8192(%r12), %rsi
    call memcpy@PLT
    jmp .Lg9_erase
.Lg9_capacity_refusal:
    movl $102, %ebx

.Lg9_erase:
    cld
    movq %r12, %rdi
    movl $1134404, %ecx
    xorl %eax, %eax
    rep stosb
    movq %r12, %rdi
    call free@PLT
    movq %rbx, %rax
    jmp .Lg9_return
.Lg9_no_allocation:
    movl $104, %eax
.Lg9_return:
    cld
    addq $72, %rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    popq %rbp
    ret

.Lg9_input100:
    movl $100, %eax
    ret
.Lg9_input102:
    movl $102, %eax
    ret
.size trnm_generation_sqlite_readback_owner_v9,.-trnm_generation_sqlite_readback_owner_v9
.section .note.GNU-stack,"",@progbits
