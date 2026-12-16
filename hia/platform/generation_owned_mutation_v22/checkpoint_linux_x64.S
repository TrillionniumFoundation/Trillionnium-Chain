/* V22 read-only physical checkpoint transport. The unchanged V11 HIA step
 * replays the complete real snapshot, stopping before its Current effect.
 * Private layout: V11 owner199488 + snapshot arena1067008. The new HIA gate
 * checks the continuation and publishes72. No Current response is invented.
 */
.text
.hidden trnm_generation_current_v11_step
.hidden trnm_generation_current_v11_snapshot
.hidden trnm_generation_owned_mutation_v22_checkpoint_gate
.hidden trnm_task_provider_new
.hidden trnm_task_provider
.hidden trnm_task_provider_reset
.hidden trnm_task_provider_free
.globl trnm_generation_owned_mutation_v22_checkpoint
.type trnm_generation_owned_mutation_v22_checkpoint,@function
trnm_generation_owned_mutation_v22_checkpoint:
    cld
    testq %rdi,%rdi
    jz .Lcp22_bad
    cmpq $237,%rsi
    jb .Lcp22_bad
    cmpq $748,%rsi
    ja .Lcp22_bad
    testq %rdx,%rdx
    jz .Lcp22_capacity
    cmpq $72,%rcx
    jb .Lcp22_capacity
    movq %rdi,%r10
    addq %rsi,%r10
    jc .Lcp22_bad
    movq %rdx,%r11
    addq $72,%r11
    jc .Lcp22_bad
    cmpq %r11,%rdi
    jae .Lcp22_ranges
    cmpq %r10,%rdx
    jb .Lcp22_bad
.Lcp22_ranges:
    pushq %rbp
    pushq %rbx
    pushq %r12
    pushq %r13
    pushq %r14
    pushq %r15
    subq $136,%rsp
    movq %rdi,0(%rsp)
    movq %rsi,%rbx
    movq %rdx,%r14
    movq %r8,24(%rsp)
    movq %r9,32(%rsp)
    movl $1,%edi
    movl $1266496,%esi
    call calloc@PLT
    movq %rax,%r12
    testq %rax,%rax
    jz .Lcp22_oom
    leaq 199488(%r12),%r13
    movq 24(%rsp),%rax
    movq %rax,24(%r12)
    movq 32(%rsp),%rax
    movq %rax,32(%r12)
    leaq 198720(%r12),%rdi
    movq 0(%rsp),%rsi
    movq %rbx,%rdx
    call memcpy@PLT
    leaq 198720(%r12),%rdi
    movq %rbx,%rsi
    leaq 64(%r12),%rdx
    movl $65536,%ecx
    leaq 65600(%r12),%r8
    movl $133120,%r9d
    call trnm_generation_current_v11_step@PLT
    movq %rax,%r15
    testq %rax,%rax
    jnz .Lcp22_cleanup
    cmpq $1,112(%r12)
    jne .Lcp22_mechanical
    cmpq $0,64(%r12)
    jne .Lcp22_mechanical
    movl $827409223,1066856(%r13)
    leaq 1066856(%r13),%rdi
    movl $36,%esi
    leaq 64(%r12),%rdx
    movl $65536,%ecx
    leaq 65600(%r12),%r8
    movl $133120,%r9d
    call trnm_generation_current_v11_step@PLT
    movq %rax,%r15
    cmpq $198,%rax
    je .Lcp22_snapshot_begin
    testq %rax,%rax
    jz .Lcp22_mechanical
    jmp .Lcp22_cleanup
.Lcp22_snapshot_begin:
    cmpq $1,64(%r12)
    jne .Lcp22_mechanical
    cmpq $1,72(%r12)
    jne .Lcp22_mechanical
    cmpq $0,88(%r12)
    jne .Lcp22_mechanical
    movq 80(%r12),%rdx
    cmpq $33,%rdx
    jb .Lcp22_mechanical
    cmpq $544,%rdx
    ja .Lcp22_mechanical
    call gm22_snapshot_transport
    movl $60,%esi
    movq %r13,%rdx
    movl $1048576,%ecx
    call gm22_checkpoint_audit
    movq %r13,%rdi
    movl $1048576,%esi
    leaq 64(%r12),%rdx
    movl $65536,%ecx
    leaq 65600(%r12),%r8
    movl $133120,%r9d
    call trnm_generation_current_v11_step@PLT
    movq %rax,%r15
    cmpq $198,%rax
    je .Lcp22_publish_gate
    testq %rax,%rax
    jz .Lcp22_mechanical
    jmp .Lcp22_cleanup
.Lcp22_publish_gate:
    leaq 64(%r12),%rdi
    movl $65536,%esi
    leaq 48(%rsp),%rdx
    movl $72,%ecx
    leaq 65600(%r12),%r8
    xorl %r9d,%r9d
    call trnm_generation_owned_mutation_v22_checkpoint_gate@PLT
    movq %rax,%r15
    testq %rax,%rax
    jnz .Lcp22_cleanup
    movl $61,%esi
    leaq 48(%rsp),%rdx
    movl $72,%ecx
    call gm22_checkpoint_audit
    jmp .Lcp22_cleanup
.Lcp22_mechanical:
    movl $107,%r15d
.Lcp22_cleanup:
    cld
    movq %r12,%rdi
    movl $1266496,%ecx
    xorl %eax,%eax
    rep stosb
    movq %r12,%rdi
    call free@PLT
    testq %r15,%r15
    jnz .Lcp22_clear_stack
    movq %r14,%rdi
    leaq 48(%rsp),%rsi
    movl $72,%edx
    call memcpy@PLT
.Lcp22_clear_stack:
    cld
    leaq 48(%rsp),%rdi
    movl $72,%ecx
    xorl %eax,%eax
    rep stosb
    jmp .Lcp22_return
.Lcp22_oom:
    movl $104,%r15d
.Lcp22_return:
    movq %r15,%rax
    cld
    addq $136,%rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    popq %rbp
    ret
.Lcp22_bad:
    movl $100,%eax
    ret
.Lcp22_capacity:
    movl $102,%eax
    ret
.size trnm_generation_owned_mutation_v22_checkpoint,.-trnm_generation_owned_mutation_v22_checkpoint

.type gm22_checkpoint_audit,@function
gm22_checkpoint_audit:
    movq 24(%r12),%rax
    testq %rax,%rax
    jz .Lcp22_audit_return
    subq $8,%rsp
    movq 32(%r12),%rdi
    leaq 64(%r12),%r8
    movl $65536,%r9d
    call *%rax
    addq $8,%rsp
.Lcp22_audit_return:
    cld
    ret
.size gm22_checkpoint_audit,.-gm22_checkpoint_audit

.type gm22_snapshot_transport,@function
gm22_snapshot_transport:
.Lcp22_snapshot:
    pushq %rbx
    pushq %rbp
    pushq %r14
    pushq %r15
    subq $56,%rsp
    movq %rdx,%rbx
    leaq 1049904(%r13),%rdi
    leaq 4160(%r12),%rsi
    call memcpy@PLT
    leaq 1049904(%r13),%rbp
    movq %r13,%rdi
    xorl %esi,%esi
    movl $1048576,%edx
    call memset@PLT
    leaq 1048576(%r13),%rdi
    xorl %esi,%esi
    movl $1328,%edx
    call memset@PLT
    movq $0,1066976(%r13)
    movq $0,1066984(%r13)
    movq $0,1066992(%r13)
    movq $0,1067000(%r13)
    call trnm_task_provider_new@PLT
    movq %rax,%r14
    testq %rax,%rax
    jz .Lcp22_snapshot_oom
    movq $1,1066976(%r13)
    movl $196640,%r15d
.Lcp22_snapshot_loop:
    testq %r15,%r15
    jz .Lcp22_snapshot_bad
    decq %r15
    incq 1066984(%r13)
    movq %rbp,%rdi
    movq %rbx,%rsi
    movq %r13,%rdx
    movl $1048576,%ecx
    leaq 1048576(%r13),%r8
    movl $1328,%r9d
    call trnm_generation_current_v11_snapshot@PLT
    movq %rax,%rdx
    shrq $32,%rdx
    jnz .Lcp22_snapshot_bad
    cmpq $198,%rax
    jne .Lcp22_snapshot_terminal
    cmpq $0,24(%r13)
    jne .Lcp22_snapshot_bad
    movq 0(%r13),%rax
    movq %rax,0(%rsp)
    movq 8(%r13),%rax
    movq %rax,8(%rsp)
    movq 16(%r13),%rdx
    movq %rdx,16(%rsp)
    cmpq $8,%rdx
    jb .Lcp22_snapshot_bad
    cmpq $1544,%rdx
    ja .Lcp22_snapshot_bad
    cmpq $2,%rax
    je .Lcp22_snapshot_provider
    cmpq $3,%rax
    je .Lcp22_snapshot_provider
    cmpq $5,%rax
    je .Lcp22_snapshot_provider
    cmpq $7,%rax
    je .Lcp22_snapshot_provider
    cmpq $8,%rax
    je .Lcp22_snapshot_provider
    cmpq $9,%rax
    je .Lcp22_snapshot_provider
    cmpq $15,%rax
    jne .Lcp22_snapshot_bad
.Lcp22_snapshot_provider:
    movq %r14,%rdi
    movq 8(%rsp),%rsi
    leaq 256(%r13),%rdx
    movq 16(%rsp),%rcx
    leaq 1050448(%r13),%r8
    movl $16408,%r9d
    call trnm_task_provider@PLT
    cmpq $24,%rax
    jb .Lcp22_snapshot_bad
    cmpq $16408,%rax
    ja .Lcp22_snapshot_bad
    movq %rax,%rbx
    leaq 1050448(%r13),%rbp
    jmp .Lcp22_snapshot_loop
.Lcp22_snapshot_bad:
    movl $107,%eax
.Lcp22_snapshot_terminal:
    movq %rax,24(%rsp)
    movq %r14,%rdi
    call trnm_task_provider_reset@PLT
    movq %rax,1066992(%r13)
    testq %rax,%rax
    jz .Lcp22_snapshot_free
    cmpq $0,24(%rsp)
    je .Lcp22_snapshot_reset_failed
    cmpq $108,24(%rsp)
    jne .Lcp22_snapshot_free
.Lcp22_snapshot_reset_failed:
    movq $107,24(%rsp)
.Lcp22_snapshot_free:
    movq %r14,%rdi
    call trnm_task_provider_free@PLT
    movq $1,1067000(%r13)
    movq 24(%rsp),%rax
    jmp .Lcp22_snapshot_done
.Lcp22_snapshot_oom:
    movl $104,%eax
.Lcp22_snapshot_done:
    movq %rax,248(%r13)
    cld
    addq $56,%rsp
    popq %r15
    popq %r14
    popq %rbp
    popq %rbx
    ret
.size gm22_snapshot_transport,.-gm22_snapshot_transport
.section .note.GNU-stack,"",@progbits
