/* Hand-authored Linux x86_64 SysV transport for the v12 prepare owner.
 * Policy, SQLite SQL/handles and all journal decisions execute in HIA.
 * The live Node callback is a borrowed external owner capability.
 * Independent GAS encodings are an authoring oracle, never a C carrier.
 */
.text
.hidden trnm_generation_prepare_v12_step
.hidden trnm_generation_prepare_v12_replay_commit
.hidden trnm_generation_prepare_v12_owner
.hidden trnm_generation_prepare_v12_snapshot
.hidden trnm_generation_prepare_v12_append
.hidden trnm_task_provider_new
.hidden trnm_task_provider
.hidden trnm_task_provider_reset
.hidden trnm_task_provider_free
.ifdef TRNM_GENERATION_OWNER_OBSERVER
.hidden trnm_generation_owner_v3_observe
.endif

.globl trnm_generation_sqlite_prepare_owner_v12
.type trnm_generation_sqlite_prepare_owner_v12,@function
trnm_generation_sqlite_prepare_owner_v12:
    pushq %rbp
    pushq %rbx
    pushq %r12
    pushq %r13
    pushq %r14
    pushq %r15
    subq $24, %rsp
    movq %r8, 0(%rsp)
    movq %r9, 8(%rsp)
    movq %rdi, %r12
    movq %rsi, %r13
    movq %rdx, %r14
    testq %r12, %r12
    jz .Lv12_public100
    cmpq $757, %r13
    jb .Lv12_public100
    cmpq $1268, %r13
    ja .Lv12_public100
    testq %r14, %r14
    jz .Lv12_public102
    cmpq $72, %rcx
    jb .Lv12_public102
    cmpq $0, 8(%rsp)
    je .Lv12_public100
    movq %r12, %rax
    addq %r13, %rax
    jc .Lv12_public100
    movq %r14, %rdx
    addq $72, %rdx
    jc .Lv12_public100
    cmpq %r14, %rax
    jbe .Lv12_allocate
    cmpq %r12, %rdx
    ja .Lv12_public100
.Lv12_allocate:
    movl $1, %edi
    movl $4702880, %esi
    call calloc@PLT
    testq %rax, %rax
    jz .Lv12_public104
    movq %rax, %r15
    leaq 4684572(%r15), %rdi
    movq %r12, %rsi
    movq %r13, %rdx
    call memcpy@PLT
    call trnm_task_provider_new@PLT
    movq %rax, %rbx
    movl $104, %ebp
    testq %rbx, %rbx
    jz .Lv12_publish
    movq %r15, %rdi
    movq %rbx, %rsi
    movq %r13, %rdx
    movq 0(%rsp), %rcx
    movq 8(%rsp), %r8
    call .Lv12_run
    movq %rax, %rbp
    movq %rbx, %rdi
    call trnm_task_provider_reset@PLT
    testq %rbp, %rbp
    jnz .Lv12_provider_free
    testq %rax, %rax
    jz .Lv12_provider_free
    movl $106, %ebp
.Lv12_provider_free:
    movq %rbx, %rdi
    call trnm_task_provider_free@PLT
.Lv12_publish:
    testq %rbp, %rbp
    jnz .Lv12_erase
    movq %r14, %rdi
    leaq 300160(%r15), %rsi
    movl $72, %edx
    call memcpy@PLT
.Lv12_erase:
    cld
    movq %r15, %rdi
    movl $4702880, %ecx
    xorl %eax, %eax
    rep stosb
    movq %r15, %rdi
    call free@PLT
    movq %rbp, %rax
    jmp .Lv12_public_return
.Lv12_public100:
    movl $100, %eax
    jmp .Lv12_public_return
.Lv12_public102:
    movl $102, %eax
    jmp .Lv12_public_return
.Lv12_public104:
    movl $104, %eax
.Lv12_public_return:
    addq $24, %rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    popq %rbp
    ret
.size trnm_generation_sqlite_prepare_owner_v12,.-trnm_generation_sqlite_prepare_owner_v12

/* Old owner phase >=4, or actual Replay COMMIT STEP issued (marker>=2). */
.type .Lv12_refusal,@function
.Lv12_refusal:
    movl $107, %eax
    cmpq $4, 1376256(%rdi)
    jae .Lv12_uncertain
    cmpq $2, 2493952(%rdi)
    jb .Lv12_refusal_return
.Lv12_uncertain:
    movl $106, %eax
.Lv12_refusal_return:
    ret
.size .Lv12_refusal,.-.Lv12_refusal

/* b, provider, captured input extent, Node context, Node callback.
 * Stack: 0 context; 8 callback; 16 action; 24 request extent.
 */
.type .Lv12_run,@function
.Lv12_run:
    pushq %rbp
    pushq %rbx
    pushq %r12
    pushq %r13
    pushq %r14
    pushq %r15
    subq $40, %rsp
    movq %rdi, %r12
    movq %rsi, %r13
    movq %rdx, %r15
    movq %rcx, 0(%rsp)
    movq %r8, 8(%rsp)
    leaq 4684572(%r12), %r14
    xorl %ebx, %ebx
.Lv12_run_loop:
    cmpl $8, %ebx
    jae .Lv12_run_refuse
    movq %r14, %rdi
    movq %r15, %rsi
    movq %r12, %rdx
    movl $327680, %ecx
    leaq 327680(%r12), %r8
    movl $1048576, %r9d
    call trnm_generation_prepare_v12_step@PLT
    incl %ebx
    movq %rax, %rdx
    shrq $32, %rdx
    jnz .Lv12_run_refuse
    cmpl $198, %eax
    jne .Lv12_run_terminal
    cmpq $0, 300024(%r12)
    jne .Lv12_run_refuse
    movq 300008(%r12), %rbp
    cmpq $1, %rbp
    jb .Lv12_run_refuse
    cmpq $6, %rbp
    ja .Lv12_run_refuse
    cmpq %rbp, 300000(%r12)
    jne .Lv12_run_refuse
    movq %rbp, 16(%rsp)
    movq 300016(%r12), %rax
    cmpq $17040, %rax
    ja .Lv12_run_refuse
    movq %rax, 24(%rsp)
    cmpq $2, %rbp
    je .Lv12_run_node
    testq %rax, %rax
    jz .Lv12_run_refuse
    cmpq $3, %rbp
    je .Lv12_run_owner
    cmpq $1, %rbp
    je .Lv12_run_initial
    cmpq $4, %rbp
    je .Lv12_run_rescan
    cmpq $5, %rbp
    je .Lv12_run_commit
    cmpq $188, %rax
    jne .Lv12_run_refuse
    movl $5, %edx
    jmp .Lv12_run_leaf
.Lv12_run_initial:
    cmpq $33, %rax
    jb .Lv12_run_refuse
    cmpq $544, %rax
    ja .Lv12_run_refuse
    movl $1, %edx
    jmp .Lv12_run_leaf
.Lv12_run_rescan:
    cmpq $188, %rax
    jne .Lv12_run_refuse
    movl $3, %edx
    jmp .Lv12_run_leaf
.Lv12_run_commit:
    cmpq $56, %rax
    jne .Lv12_run_refuse
    movl $6, %edx
.Lv12_run_leaf:
    movq %r12, %rdi
    movq %r13, %rsi
    leaq 303104(%r12), %rcx
    movq 24(%rsp), %r8
    call .Lv12_leaf
    testl %eax, %eax
    jz .Lv12_run_refuse
    leaq 2490368(%r12), %r14
    movl $1048576, %r15d
    jmp .Lv12_run_loop
.Lv12_run_owner:
    leaq 4685840(%r12), %rdi
    leaq 303104(%r12), %rsi
    movq 24(%rsp), %rdx
    call memcpy@PLT
    movq %r12, %rdi
    movq %r13, %rsi
    movq 24(%rsp), %rdx
    call .Lv12_owner
    movq %rax, 1376504(%r12)
    leaq 1376256(%r12), %r14
    movl $65536, %r15d
    jmp .Lv12_run_loop
.Lv12_run_node:
    movq 300040(%r12), %rsi
    cmpq $1, %rsi
    je .Lv12_run_clock
    cmpq $2, %rsi
    je .Lv12_run_funding
    cmpq $3, %rsi
    jne .Lv12_run_refuse
    cmpq $601, 24(%rsp)
    jne .Lv12_run_refuse
    jmp .Lv12_run_callback
.Lv12_run_clock:
    cmpq $0, 24(%rsp)
    jne .Lv12_run_refuse
    jmp .Lv12_run_callback
.Lv12_run_funding:
    cmpq $33, 24(%rsp)
    jne .Lv12_run_refuse
.Lv12_run_callback:
    movq 0(%rsp), %rdi
    leaq 303104(%r12), %rdx
    movq 24(%rsp), %rcx
    leaq 3639332(%r12), %r8
    movl $1045240, %r9d
    call *8(%rsp)
    cmpq $8, %rax
    jb .Lv12_run_refuse
    cmpq $1045240, %rax
    ja .Lv12_run_refuse
    movq %rax, %r15
    leaq 3639332(%r12), %r14
    jmp .Lv12_run_loop
.Lv12_run_terminal:
    cmpq $7, 300000(%r12)
    jne .Lv12_run_refuse
    cmpq $0, 300008(%r12)
    jne .Lv12_run_refuse
    cmpq $0, 300016(%r12)
    jne .Lv12_run_refuse
    movl %eax, %eax
    cmpq %rax, 300032(%r12)
    jne .Lv12_run_refuse
    testq %rax, %rax
    jnz .Lv12_run_terminal_error
    cmpq $72, 300024(%r12)
    jne .Lv12_run_refuse
    jmp .Lv12_run_return
.Lv12_run_terminal_error:
    cmpq $0, 300024(%r12)
    jne .Lv12_run_refuse
    jmp .Lv12_run_return
.Lv12_run_refuse:
    movq %r12, %rdi
    call .Lv12_refusal
.Lv12_run_return:
    addq $40, %rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    popq %rbp
    ret
.size .Lv12_run,.-.Lv12_run

/* Frozen v3 write-owner controller. The first real action1 request must match
 * the actual journal/path already opened by this invocation; then the existing
 * real held snapshot is fed back without clearing it or reopening a database.
 */
.type .Lv12_owner,@function
.Lv12_owner:
    pushq %rbp
    pushq %rbx
    pushq %r12
    pushq %r13
    pushq %r14
    pushq %r15
    subq $24, %rsp
    movq %rdi, %r12
    movq %rsi, %r13
    movq %rdx, %r15
    leaq 4685840(%r12), %r14
    xorl %ebx, %ebx
.Lv12_owner_loop:
    cmpl $7, %ebx
    jae .Lv12_owner_exhausted
    movq %r14, %rdi
    movq %r15, %rsi
    leaq 1376256(%r12), %rdx
    movl $65536, %ecx
    leaq 1441792(%r12), %r8
    movl $1048576, %r9d
    call trnm_generation_prepare_v12_owner@PLT
    incl %ebx
    movl $107, %ebp
    cmpq $4, 1376256(%r12)
    jb .Lv12_owner_refusal_ready
    movl $106, %ebp
.Lv12_owner_refusal_ready:
    movq %rax, %rdx
    shrq $32, %rdx
    jnz .Lv12_owner_refuse
    cmpl $198, %eax
    jne .Lv12_owner_terminal
    cmpq $0, 1376280(%r12)
    jne .Lv12_owner_refuse
    movq 1376264(%r12), %rdx
    cmpq $1, %rdx
    jb .Lv12_owner_refuse
    cmpq $5, %rdx
    ja .Lv12_owner_refuse
    movq %rdx, 0(%rsp)
    movq 1376272(%r12), %r8
    testq %r8, %r8
    jz .Lv12_owner_refuse
    cmpq $17116, %r8
    ja .Lv12_owner_refuse
    cmpq $1, %rdx
    je .Lv12_owner_initial
    movq %r12, %rdi
    movq %r13, %rsi
    leaq 1409024(%r12), %rcx
    call .Lv12_leaf
    testl %eax, %eax
    jz .Lv12_owner_leaf_refuse
    movq 0(%rsp), %rax
    cmpq $3, %rax
    je .Lv12_owner_scan
    cmpq $5, %rax
    je .Lv12_owner_scan
    leaq 3538944(%r12), %r14
    movl $65536, %r15d
    jmp .Lv12_owner_loop
.Lv12_owner_initial:
    cmpl $1, %ebx
    jne .Lv12_owner_refuse
    cmpq $33, %r8
    jb .Lv12_owner_refuse
    cmpq $544, %r8
    ja .Lv12_owner_refuse
    cmpq %r8, 300232(%r12)
    jne .Lv12_owner_refuse
    leaq 1409024(%r12), %rsi
    leaq 302080(%r12), %rdi
    movq %r8, %rcx
    cld
    repe cmpsb
    jne .Lv12_owner_refuse
.Lv12_owner_scan:
    leaq 2490368(%r12), %r14
    movl $1048576, %r15d
    jmp .Lv12_owner_loop
.Lv12_owner_terminal:
    testl %eax, %eax
    jnz .Lv12_owner_terminal_error
    cmpq $6, 1376256(%r12)
    jne .Lv12_owner_refuse
    cmpq $40, 1376280(%r12)
    jne .Lv12_owner_refuse
    jmp .Lv12_owner_return
.Lv12_owner_terminal_error:
    cmpq $0, 1376280(%r12)
    jne .Lv12_owner_refuse
    jmp .Lv12_owner_return
.Lv12_owner_leaf_refuse:
    movl $107, %eax
    cmpq $4, 0(%rsp)
    jb .Lv12_owner_return
    movl $106, %eax
    jmp .Lv12_owner_return
.Lv12_owner_exhausted:
    movl $107, %ebp
    cmpq $4, 1376256(%r12)
    jb .Lv12_owner_refuse
    movl $106, %ebp
.Lv12_owner_refuse:
    movq %rbp, %rax
.Lv12_owner_return:
    addq $24, %rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    popq %rbp
    ret
.size .Lv12_owner,.-.Lv12_owner

/* b, provider, physical mode, initial raw, initial extent.
 * Modes1..5 preserve the old v4/v7 leaf contract. Mode6 is the new real
 * Replay COMMIT continuation (four HIA invocations and no CLOSE request).
 * Stack: raw0, extent8, calls16, phase24, opcode32, width40, budget48.
 */
.type .Lv12_leaf,@function
.Lv12_leaf:
    pushq %rbp
    pushq %rbx
    pushq %r12
    pushq %r13
    pushq %r14
    pushq %r15
    subq $72, %rsp
    movq %rdi, %r12
    movq %rsi, %r13
    movq %rdx, %r14
    movq %rcx, 0(%rsp)
    movq %r8, 8(%rsp)
    testq %r8, %r8
    jz .Lv12_leaf_refuse
    cmpq $17116, %r8
    ja .Lv12_leaf_refuse
    cmpq $1, %r14
    jb .Lv12_leaf_refuse
    cmpq $6, %r14
    ja .Lv12_leaf_refuse
    movq $196736, 48(%rsp)
    cmpq $1, %r14
    je .Lv12_leaf_scan
    cmpq $3, %r14
    je .Lv12_leaf_scan
    cmpq $5, %r14
    je .Lv12_leaf_scan
    cmpq $6, %r14
    je .Lv12_leaf_commit
    leaq 3538944(%r12), %r15
    movl $65536, %ebp
    leaq trnm_generation_prepare_v12_append(%rip), %rbx
    jmp .Lv12_leaf_copy
.Lv12_leaf_commit:
    movq $4, 48(%rsp)
    leaq 2490368(%r12), %r15
    movl $1048576, %ebp
    leaq trnm_generation_prepare_v12_replay_commit(%rip), %rbx
    jmp .Lv12_leaf_copy
.Lv12_leaf_scan:
    leaq 2490368(%r12), %r15
    movl $1048576, %ebp
    leaq trnm_generation_prepare_v12_snapshot(%rip), %rbx
.Lv12_leaf_copy:
    leaq 3605808(%r12), %rdi
    movq 0(%rsp), %rsi
    movq 8(%rsp), %rdx
    call memcpy@PLT
    leaq 3605808(%r12), %rax
    movq %rax, 0(%rsp)
    cmpq $1, %r14
    je .Lv12_leaf_clear
    cmpq $2, %r14
    jne .Lv12_leaf_work
.Lv12_leaf_clear:
    movq %r15, %rdi
    xorl %esi, %esi
    movq %rbp, %rdx
    call memset@PLT
.Lv12_leaf_work:
    leaq 3604480(%r12), %rdi
    xorl %esi, %esi
    movl $1328, %edx
    call memset@PLT
    movq $0, 16(%rsp)
.Lv12_leaf_loop:
    movq 48(%rsp), %rax
    cmpq %rax, 16(%rsp)
    jae .Lv12_leaf_refuse
    movq 0(%rsp), %rdi
    movq 8(%rsp), %rsi
    movq %r15, %rdx
    movq %rbp, %rcx
    leaq 3604480(%r12), %r8
    movl $1328, %r9d
    call *%rbx
    incq 16(%rsp)
    movq %rax, %rdx
    shrq $32, %rdx
    jnz .Lv12_leaf_refuse
    cmpl $198, %eax
    je .Lv12_leaf_pending
    movl %eax, %eax
    movq %rax, 248(%r15)
    movl $1, %eax
    jmp .Lv12_leaf_return
.Lv12_leaf_pending:
    movq 0(%r15), %rax
    movq %rax, 24(%rsp)
    movq 8(%r15), %rax
    movq %rax, 32(%rsp)
    movq 16(%r15), %rax
    movq %rax, 40(%rsp)
    cmpq $0, 24(%r15)
    jne .Lv12_leaf_refuse
    movq %r14, %rdi
    movq 32(%rsp), %rsi
    call .Lv12_opcode
    testl %eax, %eax
    jz .Lv12_leaf_refuse
    movq 40(%rsp), %rdx
    cmpq $8, %rdx
    jb .Lv12_leaf_refuse
    cmpq $16408, %rdx
    ja .Lv12_leaf_refuse
    movq %rbp, %rax
    subq $256, %rax
    cmpq %rax, %rdx
    ja .Lv12_leaf_refuse
    movq %r13, %rdi
    movq 32(%rsp), %rsi
    leaq 256(%r15), %rdx
    movq 40(%rsp), %rcx
    leaq 3622924(%r12), %r8
    movl $16408, %r9d
    call trnm_task_provider@PLT
    cmpq $24, %rax
    jb .Lv12_leaf_refuse
    cmpq $16408, %rax
    ja .Lv12_leaf_refuse
    movq %rax, 8(%rsp)
.ifdef TRNM_GENERATION_OWNER_OBSERVER
    movq %r14, %rdi
    movq 24(%rsp), %rsi
    movq 32(%rsp), %rdx
    movq %rax, %rcx
    leaq 3622924(%r12), %r8
    call trnm_generation_owner_v3_observe@PLT
.endif
    leaq 3622924(%r12), %rax
    movq %rax, 0(%rsp)
    jmp .Lv12_leaf_loop
.Lv12_leaf_refuse:
    xorl %eax, %eax
.Lv12_leaf_return:
    addq $72, %rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    popq %rbp
    ret
.size .Lv12_leaf,.-.Lv12_leaf

/* Original mode-specific opcodes; the new COMMIT mode6 only permits5/7/9. */
.type .Lv12_opcode,@function
.Lv12_opcode:
    cmpq $5, %rsi
    je .Lv12_opcode_yes
    cmpq $7, %rsi
    je .Lv12_opcode_yes
    cmpq $9, %rsi
    je .Lv12_opcode_yes
    cmpq $1, %rdi
    je .Lv12_opcode_one
    cmpq $2, %rdi
    je .Lv12_opcode_two
    cmpq $3, %rdi
    je .Lv12_opcode_read
    cmpq $5, %rdi
    je .Lv12_opcode_five
.Lv12_opcode_no:
    xorl %eax, %eax
    ret
.Lv12_opcode_one:
    cmpq $2, %rsi
    je .Lv12_opcode_yes
    cmpq $4, %rsi
    je .Lv12_opcode_yes
    cmpq $15, %rsi
    je .Lv12_opcode_yes
    jmp .Lv12_opcode_read
.Lv12_opcode_two:
    cmpq $6, %rsi
    je .Lv12_opcode_yes
    cmpq $10, %rsi
    je .Lv12_opcode_yes
    jmp .Lv12_opcode_no
.Lv12_opcode_five:
    cmpq $3, %rsi
    je .Lv12_opcode_yes
.Lv12_opcode_read:
    cmpq $8, %rsi
    jne .Lv12_opcode_no
.Lv12_opcode_yes:
    movl $1, %eax
    ret
.size .Lv12_opcode,.-.Lv12_opcode
.section .note.GNU-stack,"",@progbits
