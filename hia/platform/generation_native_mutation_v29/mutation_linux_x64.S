/* V22 owned mutation transport. All checkpoint comparisons, action outcome
 * ordering, quarantine decisions and request packets belong to HIA.
 * Opaque allocation141456: magic0, V20 handle8, busy16, cleanup-only24,
 * construction error32, audit40/context48, state64/8192, work8256/133120,
 * physical result141376/80. The Node capability is borrowed per prepare.
 */
.text
.equ GM22_MAGIC,0x214e574f32324d47
.equ GM22_BYTES,141456
.hidden trnm_generation_recoverable_owner_v20_new
.hidden trnm_generation_recoverable_owner_v20_request
.hidden trnm_generation_recoverable_owner_v20_close
.hidden trnm_generation_recoverable_owner_v20_construction_error
.hidden trnm_generation_recoverable_owner_v20_is_witness_unavailable
.hidden trnm_generation_owned_mutation_v22_step
.hidden trnm_generation_sqlite_fenced_prepare_v21

.globl trnm_generation_owned_mutation_v22_new
.type trnm_generation_owned_mutation_v22_new,@function
trnm_generation_owned_mutation_v22_new:
    cld
    pushq %rbp
    pushq %rbx
    pushq %r12
    pushq %r13
    pushq %r14
    pushq %r15
    subq $72,%rsp
    movq %rdi,0(%rsp)
    movq %rsi,8(%rsp)
    movq %rdx,16(%rsp)
    movq %rcx,24(%rsp)
    movq %r8,32(%rsp)
    movq %r9,40(%rsp)
    movl $1,%edi
    movl $GM22_BYTES,%esi
    call calloc@PLT
    movq %rax,%r12
    testq %rax,%rax
    jz .Lnew22_retained
    movabsq $GM22_MAGIC,%rax
    movq %rax,0(%r12)
    movq $1,16(%r12)
    movq 0(%rsp),%rdi
    movq 8(%rsp),%rsi
    movq 16(%rsp),%rdx
    movq 24(%rsp),%rcx
    movq 32(%rsp),%r8
    movq 40(%rsp),%r9
    call trnm_generation_recoverable_owner_v20_new@PLT
    movq %rax,%r13
    movq %rdx,8(%r12)
    testq %rdx,%rdx
    jz .Lnew22_free
    movq 40(%rsp),%rdi
    movq 32(%rdi),%rax
    movq %rax,40(%r12)
    movq 40(%rdi),%rax
    movq %rax,48(%r12)
    cmpq $119,%r13
    je .Lnew22_inner_pending
    testq %r13,%r13
    jnz .Lnew22_pending
    movq 0(%rsp),%rax
    movl 4(%rax),%esi
    leaq 16(%rax),%rdi
    xorl %r14d,%r14d
    xorl %r15d,%r15d
    call gm22_drive
    movq %rax,%r13
    testq %rax,%rax
    jnz .Lnew22_failed_open
    leaq 8256(%r12),%rdi
    movl $133200,%ecx
    xorl %eax,%eax
    rep stosb
    movq $0,16(%r12)
    movq %r12,%rdx
    xorl %eax,%eax
    jmp .Lnew22_return
.Lnew22_inner_pending:
    movq 8(%r12),%rdi
    call trnm_generation_recoverable_owner_v20_construction_error@PLT
    movq %rax,%r13
    jmp .Lnew22_pending
.Lnew22_failed_open:
    movq %r13,32(%r12)
    movq 8(%r12),%rdi
    call trnm_generation_recoverable_owner_v20_close@PLT
    testq %rax,%rax
    jz .Lnew22_free
    cmpq $118,%rax
    je .Lnew22_free
.Lnew22_pending:
    movq %r13,32(%r12)
    movq $1,24(%r12)
    movq $0,16(%r12)
    movq %r12,%rdx
    movl $119,%eax
    jmp .Lnew22_return
.Lnew22_free:
    cld
    movq %r12,%rdi
    movl $GM22_BYTES,%ecx
    xorl %eax,%eax
    rep stosb
    movq %r12,%rdi
    call free@PLT
    movq %r13,%rax
    xorl %edx,%edx
    jmp .Lnew22_return
.Lnew22_retained:
    movl $199,%eax
    xorl %edx,%edx
.Lnew22_return:
    cld
    addq $72,%rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    popq %rbp
    ret
.size trnm_generation_owned_mutation_v22_new,.-trnm_generation_owned_mutation_v22_new

.globl trnm_generation_owned_mutation_v22_prepare
.type trnm_generation_owned_mutation_v22_prepare,@function
trnm_generation_owned_mutation_v22_prepare:
    cld
    pushq %rbp
    pushq %rbx
    pushq %r12
    pushq %r13
    pushq %r14
    pushq %r15
    subq $88,%rsp
    movq %rdi,%r12
    movq %rsi,0(%rsp)
    movq %rdx,8(%rsp)
    movq %rcx,16(%rsp)
    movq %r8,24(%rsp)
    movq %r9,%r14
    movq 144(%rsp),%r15
    testq %r12,%r12
    jz .Lprepare22_bad
    movabsq $GM22_MAGIC,%rax
    cmpq %rax,0(%r12)
    jne .Lprepare22_bad
    movl $1,%eax
    xchgq %rax,16(%r12)
    testq %rax,%rax
    jnz .Lprepare22_busy
    cmpq $0,24(%r12)
    jne .Lprepare22_pending
    testq %rsi,%rsi
    jz .Lprepare22_owned_bad
    cmpq $757,%rdx
    jb .Lprepare22_owned_bad
    cmpq $1268,%rdx
    ja .Lprepare22_owned_bad
    testq %rcx,%rcx
    jz .Lprepare22_capacity
    cmpq $72,%r8
    jb .Lprepare22_capacity
    testq %r15,%r15
    jz .Lprepare22_owned_bad
    movq %rsi,%r9
    addq %rdx,%r9
    jc .Lprepare22_owned_bad
    movq %rcx,%r10
    addq $72,%r10
    jc .Lprepare22_owned_bad
    cmpq %r10,%rsi
    jae .Lprepare22_owner_range
    cmpq %r9,%rcx
    jb .Lprepare22_owned_bad
.Lprepare22_owner_range:
    movq %r12,%r11
    addq $GM22_BYTES,%r11
    jc .Lprepare22_owned_bad
    cmpq %r9,%r12
    jae .Lprepare22_output_range
    cmpq %r11,%rsi
    jb .Lprepare22_owned_bad
.Lprepare22_output_range:
    cmpq %r10,%r12
    jae .Lprepare22_execute
    cmpq %r11,%rcx
    jb .Lprepare22_owned_bad
.Lprepare22_execute:
    movq 0(%rsp),%rdi
    movq 8(%rsp),%rsi
    call gm22_drive
    movq %rax,%rbx
    leaq 8256(%r12),%rdi
    movl $133200,%ecx
    xorl %eax,%eax
    rep stosb
    testq %rbx,%rbx
    jnz .Lprepare22_unlock
    movq 16(%rsp),%rdi
    leaq 448(%r12),%rsi
    movl $72,%edx
    call memcpy@PLT
    jmp .Lprepare22_unlock
.Lprepare22_owned_bad:
    movl $100,%ebx
    jmp .Lprepare22_unlock
.Lprepare22_capacity:
    movl $102,%ebx
    jmp .Lprepare22_unlock
.Lprepare22_pending:
    movl $119,%ebx
.Lprepare22_unlock:
    movq $0,16(%r12)
    movq %rbx,%rax
    jmp .Lprepare22_return
.Lprepare22_bad:
    movl $100,%eax
    jmp .Lprepare22_return
.Lprepare22_busy:
    movl $107,%eax
.Lprepare22_return:
    cld
    addq $88,%rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    popq %rbp
    ret
.size trnm_generation_owned_mutation_v22_prepare,.-trnm_generation_owned_mutation_v22_prepare

/* r12 owns the exclusive wrapper borrow; r14/r15 are the per-call Node
 * capability. Only HIA chooses an action. Every physical result is status8 +
 * checkpoint/commit72. The actual-after read is requested by HIA after every
 * prepare result, including errors. */
.type gm22_drive,@function
gm22_drive:
    pushq %rbx
    pushq %rbp
    pushq %r13
    subq $32,%rsp
    movq %rdi,%rbx
    movq %rsi,%rbp
    movl $9,%r13d
.Ldrive22_step:
    testq %r13,%r13
    jz .Ldrive22_bad
    decq %r13
    movl $70,%esi
    movq %rbx,%rdx
    movq %rbp,%rcx
    call gm22_audit
    movq %rbx,%rdi
    movq %rbp,%rsi
    leaq 64(%r12),%rdx
    movl $8192,%ecx
    leaq 8256(%r12),%r8
    movl $133120,%r9d
    call trnm_generation_owned_mutation_v22_step@PLT
    movq %rax,0(%rsp)
    movl $71,%esi
    movq %rbx,%rdx
    movq %rbp,%rcx
    call gm22_audit
    movq 0(%rsp),%rax
    movq %rax,%rdx
    shrq $32,%rdx
    jnz .Ldrive22_bad
    cmpq %rax,96(%r12)
    jne .Ldrive22_bad
    cmpq $198,%rax
    jne .Ldrive22_terminal
    cmpq $0,88(%r12)
    jne .Ldrive22_bad
    leaq 141376(%r12),%rdi
    xorl %esi,%esi
    movl $80,%edx
    call memset@PLT
    movq 72(%r12),%rax
    cmpq $1,%rax
    je .Ldrive22_checkpoint
    cmpq $2,%rax
    je .Ldrive22_request
    cmpq $3,%rax
    je .Ldrive22_prepare
    jmp .Ldrive22_bad
.Ldrive22_checkpoint:
    movq 64(%r12),%rax
    cmpq $1,%rax
    je .Ldrive22_checkpoint_call
    cmpq $4,%rax
    je .Ldrive22_checkpoint_call
    cmpq $6,%rax
    jne .Ldrive22_bad
.Ldrive22_checkpoint_call:
    movq 80(%r12),%rsi
    cmpq $237,%rsi
    jb .Ldrive22_bad
    cmpq $748,%rsi
    ja .Ldrive22_bad
    leaq 2624(%r12),%rdi
    leaq 141384(%r12),%rdx
    movl $72,%ecx
    movq 40(%r12),%r8
    movq 48(%r12),%r9
    call trnm_generation_owned_mutation_v22_checkpoint@PLT
    jmp .Ldrive22_respond
.Ldrive22_request:
    movq 64(%r12),%rax
    cmpq $2,%rax
    je .Ldrive22_request_call
    cmpq $5,%rax
    jne .Ldrive22_bad
.Ldrive22_request_call:
    cmpq $168,80(%r12)
    jne .Ldrive22_bad
    movq 8(%r12),%rdi
    leaq 2624(%r12),%rsi
    movl $168,%edx
    leaq 141384(%r12),%rcx
    movl $72,%r8d
    call trnm_generation_recoverable_owner_v20_request@PLT
    jmp .Ldrive22_respond
.Ldrive22_prepare:
    cmpq $3,64(%r12)
    jne .Ldrive22_bad
    testq %r15,%r15
    jz .Ldrive22_bad
    movq 80(%r12),%rsi
    cmpq $829,%rsi
    jb .Ldrive22_bad
    cmpq $1340,%rsi
    ja .Ldrive22_bad
    leaq 2624(%r12),%rdi
    leaq 141384(%r12),%rdx
    movl $72,%ecx
    movq %r14,%r8
    movq %r15,%r9
    call trnm_generation_sqlite_fenced_prepare_v21@PLT
.Ldrive22_respond:
    movq %rax,141376(%r12)
    leaq 141376(%r12),%rbx
    movl $80,%ebp
    jmp .Ldrive22_step
.Ldrive22_terminal:
    cmpq $0,64(%r12)
    jne .Ldrive22_bad
    cmpq $0,72(%r12)
    jne .Ldrive22_bad
    cmpq $0,80(%r12)
    jne .Ldrive22_bad
    testq %rax,%rax
    jnz .Ldrive22_refused
    cmpq $2,112(%r12)
    jne .Ldrive22_bad
    cmpq $1,120(%r12)
    je .Ldrive22_opened
    cmpq $2,120(%r12)
    jne .Ldrive22_bad
    cmpq $72,88(%r12)
    jne .Ldrive22_bad
    jmp .Ldrive22_return
.Ldrive22_opened:
    cmpq $0,88(%r12)
    jne .Ldrive22_bad
    jmp .Ldrive22_return
.Ldrive22_refused:
    cmpq $0,88(%r12)
    jne .Ldrive22_bad
    jmp .Ldrive22_return
.Ldrive22_bad:
    movl $843468103,8(%rsp)
    movq $107,12(%rsp)
    leaq 8(%rsp),%rdi
    movl $12,%esi
    leaq 64(%r12),%rdx
    movl $8192,%ecx
    leaq 8256(%r12),%r8
    movl $133120,%r9d
    call trnm_generation_owned_mutation_v22_step@PLT
    movl $107,%eax
.Ldrive22_return:
    cld
    addq $32,%rsp
    popq %r13
    popq %rbp
    popq %rbx
    ret
.size gm22_drive,.-gm22_drive

.type gm22_audit,@function
gm22_audit:
    movq 40(%r12),%rax
    testq %rax,%rax
    jz .Laudit22_return
    subq $8,%rsp
    movq 48(%r12),%rdi
    leaq 64(%r12),%r8
    movl $8192,%r9d
    call *%rax
    addq $8,%rsp
.Laudit22_return:
    cld
    ret
.size gm22_audit,.-gm22_audit

.globl trnm_generation_owned_mutation_v22_is_quarantined
.type trnm_generation_owned_mutation_v22_is_quarantined,@function
trnm_generation_owned_mutation_v22_is_quarantined:
    cld
    testq %rdi,%rdi
    jz .Lget22_bad
    movabsq $GM22_MAGIC,%rax
    cmpq %rax,0(%rdi)
    jne .Lget22_bad
    cmpq $0,16(%rdi)
    jne .Lget22_busy
    cmpq $0,24(%rdi)
    jne .Lget22_pending
    movq 104(%rdi),%rax
    ret
.size trnm_generation_owned_mutation_v22_is_quarantined,.-trnm_generation_owned_mutation_v22_is_quarantined

.globl trnm_generation_owned_mutation_v22_is_witness_unavailable
.type trnm_generation_owned_mutation_v22_is_witness_unavailable,@function
trnm_generation_owned_mutation_v22_is_witness_unavailable:
    cld
    testq %rdi,%rdi
    jz .Lget22_bad
    movabsq $GM22_MAGIC,%rax
    cmpq %rax,0(%rdi)
    jne .Lget22_bad
    cmpq $0,16(%rdi)
    jne .Lget22_busy
    cmpq $0,24(%rdi)
    jne .Lget22_pending
    movq 8(%rdi),%rdi
    jmp trnm_generation_recoverable_owner_v20_is_witness_unavailable@PLT
.size trnm_generation_owned_mutation_v22_is_witness_unavailable,.-trnm_generation_owned_mutation_v22_is_witness_unavailable

.globl trnm_generation_owned_mutation_v22_construction_error
.type trnm_generation_owned_mutation_v22_construction_error,@function
trnm_generation_owned_mutation_v22_construction_error:
    cld
    testq %rdi,%rdi
    jz .Lget22_bad
    movabsq $GM22_MAGIC,%rax
    cmpq %rax,0(%rdi)
    jne .Lget22_bad
    cmpq $0,16(%rdi)
    jne .Lget22_busy
    movq 32(%rdi),%rax
    ret
.Lget22_bad:
    movl $100,%eax
    ret
.Lget22_busy:
    movl $107,%eax
    ret
.Lget22_pending:
    movl $119,%eax
    ret
.size trnm_generation_owned_mutation_v22_construction_error,.-trnm_generation_owned_mutation_v22_construction_error

.globl trnm_generation_owned_mutation_v22_close
.type trnm_generation_owned_mutation_v22_close,@function
trnm_generation_owned_mutation_v22_close:
    cld
    testq %rdi,%rdi
    jz .Lget22_bad
    movabsq $GM22_MAGIC,%rax
    cmpq %rax,0(%rdi)
    jne .Lget22_bad
    movl $1,%eax
    xchgq %rax,16(%rdi)
    testq %rax,%rax
    jnz .Lget22_busy
    pushq %rbx
    pushq %r12
    subq $8,%rsp
    movq %rdi,%r12
    movq 8(%r12),%rdi
    call trnm_generation_recoverable_owner_v20_close@PLT
    movq %rax,%rbx
    testq %rax,%rax
    jz .Lclose22_consumed
    cmpq $118,%rax
    je .Lclose22_consumed
    movq $0,16(%r12)
    movl $107,%ebx
    jmp .Lclose22_return
.Lclose22_consumed:
    cld
    movq %r12,%rdi
    movl $GM22_BYTES,%ecx
    xorl %eax,%eax
    rep stosb
    movq %r12,%rdi
    call free@PLT
.Lclose22_return:
    movq %rbx,%rax
    cld
    addq $8,%rsp
    popq %r12
    popq %rbx
    ret
.size trnm_generation_owned_mutation_v22_close,.-trnm_generation_owned_mutation_v22_close
.section .note.GNU-stack,"",@progbits
