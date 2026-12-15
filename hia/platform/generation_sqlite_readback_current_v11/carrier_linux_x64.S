/* Hand-authored Linux x86-64 SysV current-readback owner.
 * No C compiler produces this transport. All branch authority stays in HIA.
 * Opaque owner: 0 magic; 8 current fn; 16 current context; 24 optional audit fn;
 * 32 audit context; 40 busy; 64/65536 persistent HIA state;
 * 65600/133120 HIA scratch; 198720/748 captured constructor; total 199488.
 * Per-call arena: snapshot0/1048576; leafwork1048576/1328;
 * leafinput1049904/544; reply1050448/16408; query1066856/36;
 * witness1066896/80; observational telemetry1066976/32; total1067008.
 * Callback current(ctx,out,80)->actual byte length (8 error or80 checkpoint).
 * Optional audit(ctx,event,raw,n,const_state,65536)->void, never a decision.
 * Both provider instances are closed/reset/freed before projection/publication.
 */
.text
.hidden trnm_generation_current_v11_step
.hidden trnm_generation_current_v11_snapshot
.hidden trnm_task_provider_new
.hidden trnm_task_provider
.hidden trnm_task_provider_reset
.hidden trnm_task_provider_free

.globl trnm_generation_current_v11_new
.type trnm_generation_current_v11_new,@function
trnm_generation_current_v11_new:
    cld
    testq %rdi,%rdi
    jz .Lnew_bad
    testq %rdx,%rdx
    jz .Lnew_bad
    cmpq $237,%rsi
    jb .Lnew_bad
    cmpq $748,%rsi
    ja .Lnew_bad
    movq %rdi,%rax
    addq %rsi,%rax
    jc .Lnew_bad
    pushq %rbp
    pushq %rbx
    pushq %r12
    pushq %r13
    pushq %r14
    pushq %r15
    subq $72,%rsp
    movq %rdi,0(%rsp)
    movq %rsi,%rbx
    movq %rdx,%r13
    movq %rcx,%r14
    movq %r8,%r15
    movq %r9,%rbp
    movl $1,%edi
    movl $199488,%esi
    call calloc@PLT
    testq %rax,%rax
    jz .Lnew_return
    movq %rax,%r12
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
    testq %rax,%rax
    jnz .Lnew_erase
    cmpq $1,112(%r12)
    jne .Lnew_erase
    cmpq $0,64(%r12)
    jne .Lnew_erase
    cmpq $0,104(%r12)
    jne .Lnew_erase
    cmpq $0,88(%r12)
    jne .Lnew_erase
    movabsq $0x3143544e52554e43,%rax
    movq %rax,0(%r12)
    movq %r13,8(%r12)
    movq %r14,16(%r12)
    movq %r15,24(%r12)
    movq %rbp,32(%r12)
    movq %r12,%rax
    jmp .Lnew_return
.Lnew_erase:
    cld
    movq %r12,%rdi
    movl $199488,%ecx
    xorl %eax,%eax
    rep stosb
    movq %r12,%rdi
    call free@PLT
    xorl %eax,%eax
.Lnew_return:
    cld
    addq $72,%rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    popq %rbp
    ret
.Lnew_bad:
    xorl %eax,%eax
    ret
.size trnm_generation_current_v11_new,.-trnm_generation_current_v11_new

.globl trnm_generation_current_v11_read
.type trnm_generation_current_v11_read,@function
trnm_generation_current_v11_read:
    cld
    testq %rdi,%rdi
    jz .Lread100
    movabsq $0x3143544e52554e43,%rax
    cmpq %rax,0(%rdi)
    jne .Lread100
    testq %rsi,%rsi
    jz .Lread100
    testq %rdx,%rdx
    jz .Lread102
    cmpq $720,%rcx
    jb .Lread102
    movq %rsi,%r8
    addq $32,%r8
    jc .Lread100
    movq %rcx,%r9
    cmpq $6221,%r9
    jbe .Lread_extent
    movl $6221,%r9d
.Lread_extent:
    movq %rdx,%r10
    addq %r9,%r10
    jc .Lread100
    cmpq %r10,%rsi
    jae .Lread_owner_extent
    cmpq %r8,%rdx
    jb .Lread100
.Lread_owner_extent:
    movq %rdi,%r8
    addq $199488,%r8
    jc .Lread100
    cmpq %r10,%rdi
    jae .Lread_lock
    cmpq %r8,%rdx
    jb .Lread100
.Lread_lock:
    movl $1,%eax
    xchgq %rax,40(%rdi)
    testq %rax,%rax
    jnz .Lread107
    pushq %rbp
    pushq %rbx
    pushq %r12
    pushq %r13
    pushq %r14
    pushq %r15
    subq $72,%rsp
    movq %rdi,%r12
    movq %rsi,0(%rsp)
    movq %rdx,%r14
    movq %rcx,%r15
    movl $1,%edi
    movl $1067008,%esi
    call calloc@PLT
    movq %rax,%r13
    testq %rax,%rax
    jz .Lread_oom
    movl $827409223,1066856(%r13)
    leaq 1066860(%r13),%rdi
    movq 0(%rsp),%rsi
    movl $32,%edx
    call memcpy@PLT
    leaq 1066856(%r13),%rax
    movq %rax,8(%rsp)
    movq $36,16(%rsp)
    movq $4,48(%rsp)
.Lread_step:
    cmpq $0,48(%rsp)
    je .Lread_mechanical
    decq 48(%rsp)
    movl $10,%esi
    movq 8(%rsp),%rdx
    movq 16(%rsp),%rcx
    call .Laudit
    movq 8(%rsp),%rdi
    movq 16(%rsp),%rsi
    leaq 64(%r12),%rdx
    movl $65536,%ecx
    leaq 65600(%r12),%r8
    movl $133120,%r9d
    call trnm_generation_current_v11_step@PLT
    movq %rax,56(%rsp)
    movl $11,%esi
    movq 8(%rsp),%rdx
    movq 16(%rsp),%rcx
    call .Laudit
    movq 56(%rsp),%rax
    movq %rax,%rdx
    shrq $32,%rdx
    jnz .Lread_mechanical
    cmpq $198,%rax
    jne .Lread_terminal
    cmpq $0,88(%r12)
    jne .Lread_mechanical
    movq 64(%r12),%rax
    cmpq $2,%rax
    je .Lread_witness
    cmpq $1,%rax
    je .Lread_snapshot
    cmpq $3,%rax
    jne .Lread_mechanical
.Lread_snapshot:
    cmpq $1,72(%r12)
    jne .Lread_mechanical
    movq 80(%r12),%rdx
    cmpq $33,%rdx
    jb .Lread_mechanical
    cmpq $544,%rdx
    ja .Lread_mechanical
    call .Lsnapshot
    movl $20,%esi
    movq %r13,%rdx
    movl $1048576,%ecx
    call .Laudit
    movl $21,%esi
    leaq 1066976(%r13),%rdx
    movl $32,%ecx
    call .Laudit
    movq %r13,8(%rsp)
    movq $1048576,16(%rsp)
    jmp .Lread_step
.Lread_witness:
    cmpq $2,72(%r12)
    jne .Lread_mechanical
    cmpq $0,80(%r12)
    jne .Lread_mechanical
    leaq 1066896(%r13),%rdi
    xorl %esi,%esi
    movl $80,%edx
    call memset@PLT
    movq 16(%r12),%rdi
    leaq 1066896(%r13),%rsi
    movl $80,%edx
    call *8(%r12)
    cmpq $8,%rax
    jb .Lread_mechanical
    cmpq $80,%rax
    ja .Lread_mechanical
    movq %rax,16(%rsp)
    leaq 1066896(%r13),%rax
    movq %rax,8(%rsp)
    movl $30,%esi
    movq %rax,%rdx
    movq 16(%rsp),%rcx
    call .Laudit
    jmp .Lread_step
.Lread_terminal:
    movq %rax,%rbx
    cmpq %rax,96(%r12)
    jne .Lread_mechanical
    cmpq $0,64(%r12)
    jne .Lread_mechanical
    cmpq $0,72(%r12)
    jne .Lread_mechanical
    cmpq $0,80(%r12)
    jne .Lread_mechanical
    movq 88(%r12),%rbp
    testq %rbx,%rbx
    jnz .Lread_error
    cmpq $720,%rbp
    jb .Lread_mechanical
    cmpq $6221,%rbp
    ja .Lread_mechanical
    jmp .Lread_cleanup
.Lread_error:
    testq %rbp,%rbp
    jnz .Lread_mechanical
    jmp .Lread_cleanup
.Lread_mechanical:
    movl $826622791,1066856(%r13)
    movq $107,1066860(%r13)
    leaq 1066856(%r13),%rdi
    movl $12,%esi
    leaq 64(%r12),%rdx
    movl $65536,%ecx
    leaq 65600(%r12),%r8
    movl $133120,%r9d
    call trnm_generation_current_v11_step@PLT
    movl $107,%ebx
    xorl %ebp,%ebp
.Lread_cleanup:
    movl $40,%esi
    leaq 8256(%r12),%rdx
    movq %rbp,%rcx
    call .Laudit
    cld
    movq %r13,%rdi
    movl $1067008,%ecx
    xorl %eax,%eax
    rep stosb
    movq %r13,%rdi
    call free@PLT
    leaq 65600(%r12),%rdi
    movl $133120,%ecx
    xorl %eax,%eax
    rep stosb
    testq %rbx,%rbx
    jnz .Lread_finish
    cmpq %r15,%rbp
    ja .Lread_capacity
    movq %r14,%rdi
    leaq 8256(%r12),%rsi
    movq %rbp,%rdx
    call memcpy@PLT
    jmp .Lread_finish
.Lread_capacity:
    movl $102,%ebx
    jmp .Lread_finish
.Lread_oom:
    movl $104,%ebx
.Lread_finish:
    movq $0,40(%r12)
    movq %rbx,%rax
    cld
    addq $72,%rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    popq %rbp
    ret
.Lread100:
    movl $100,%eax
    ret
.Lread102:
    movl $102,%eax
    ret
.Lread107:
    movl $107,%eax
    ret
.size trnm_generation_current_v11_read,.-trnm_generation_current_v11_read

/* Each snapshot has an independent provider lifetime and full original budget.
 * r12 owner and r13 arena remain unchanged; local callee saves preserve caller.
 * Snapshot status@248 is the actual terminal code adjusted only for cleanup.
 */
.type gc11_snapshot_transport,@function
gc11_snapshot_transport:
.Lsnapshot:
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
    jz .Lsnapshot_oom
    movq $1,1066976(%r13)
    movl $196640,%r15d
.Lsnapshot_loop:
    testq %r15,%r15
    jz .Lsnapshot_bad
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
    jnz .Lsnapshot_bad
    cmpq $198,%rax
    jne .Lsnapshot_terminal
    cmpq $0,24(%r13)
    jne .Lsnapshot_bad
    movq 0(%r13),%rax
    movq %rax,0(%rsp)
    movq 8(%r13),%rax
    movq %rax,8(%rsp)
    movq 16(%r13),%rdx
    movq %rdx,16(%rsp)
    cmpq $8,%rdx
    jb .Lsnapshot_bad
    cmpq $1544,%rdx
    ja .Lsnapshot_bad
    cmpq $2,%rax
    je .Lsnapshot_provider
    cmpq $3,%rax
    je .Lsnapshot_provider
    cmpq $5,%rax
    je .Lsnapshot_provider
    cmpq $7,%rax
    je .Lsnapshot_provider
    cmpq $8,%rax
    je .Lsnapshot_provider
    cmpq $9,%rax
    je .Lsnapshot_provider
    cmpq $15,%rax
    jne .Lsnapshot_bad
.Lsnapshot_provider:
    movq %r14,%rdi
    movq 8(%rsp),%rsi
    leaq 256(%r13),%rdx
    movq 16(%rsp),%rcx
    leaq 1050448(%r13),%r8
    movl $16408,%r9d
    call trnm_task_provider@PLT
    cmpq $24,%rax
    jb .Lsnapshot_bad
    cmpq $16408,%rax
    ja .Lsnapshot_bad
    movq %rax,%rbx
    leaq 1050448(%r13),%rbp
    jmp .Lsnapshot_loop
.Lsnapshot_bad:
    movl $107,%eax
.Lsnapshot_terminal:
    movq %rax,24(%rsp)
    movq %r14,%rdi
    call trnm_task_provider_reset@PLT
    movq %rax,1066992(%r13)
    testq %rax,%rax
    jz .Lsnapshot_free
    cmpq $0,24(%rsp)
    je .Lsnapshot_reset_failed
    cmpq $108,24(%rsp)
    jne .Lsnapshot_free
.Lsnapshot_reset_failed:
    movq $107,24(%rsp)
.Lsnapshot_free:
    movq %r14,%rdi
    call trnm_task_provider_free@PLT
    movq $1,1067000(%r13)
    movq 24(%rsp),%rax
    jmp .Lsnapshot_done
.Lsnapshot_oom:
    movl $104,%eax
.Lsnapshot_done:
    movq %rax,248(%r13)
    cld
    addq $56,%rsp
    popq %r15
    popq %r14
    popq %rbp
    popq %rbx
    ret
.size gc11_snapshot_transport,.-gc11_snapshot_transport

.type gc11_audit_borrow,@function
gc11_audit_borrow:
.Laudit:
    movq 24(%r12),%rax
    testq %rax,%rax
    jz .Laudit_return
    subq $8,%rsp
    movq 32(%r12),%rdi
    leaq 64(%r12),%r8
    movl $65536,%r9d
    call *%rax
    addq $8,%rsp
.Laudit_return:
    cld
    ret
.size gc11_audit_borrow,.-gc11_audit_borrow

.globl trnm_generation_current_v11_is_quarantined
.type trnm_generation_current_v11_is_quarantined,@function
trnm_generation_current_v11_is_quarantined:
    cld
    testq %rdi,%rdi
    jz .Lis_bad
    movabsq $0x3143544e52554e43,%rax
    cmpq %rax,0(%rdi)
    jne .Lis_bad
    movq 104(%rdi),%rax
    ret
.Lis_bad:
    movl $100,%eax
    ret
.size trnm_generation_current_v11_is_quarantined,.-trnm_generation_current_v11_is_quarantined

.globl trnm_generation_current_v11_close
.type trnm_generation_current_v11_close,@function
trnm_generation_current_v11_close:
    cld
    testq %rdi,%rdi
    jz .Lclose_bad
    movabsq $0x3143544e52554e43,%rax
    cmpq %rax,0(%rdi)
    jne .Lclose_bad
    movl $1,%eax
    xchgq %rax,40(%rdi)
    testq %rax,%rax
    jnz .Lclose_busy
    pushq %r12
    movq %rdi,%r12
    movl $199488,%ecx
    xorl %eax,%eax
    rep stosb
    movq %r12,%rdi
    call free@PLT
    popq %r12
    xorl %eax,%eax
    cld
    ret
.Lclose_bad:
    movl $100,%eax
    ret
.Lclose_busy:
    movl $107,%eax
    ret
.size trnm_generation_current_v11_close,.-trnm_generation_current_v11_close
.section .note.GNU-stack,"",@progbits
