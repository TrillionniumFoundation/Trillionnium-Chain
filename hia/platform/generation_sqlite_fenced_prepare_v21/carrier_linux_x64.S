/* Hand-authored Linux x86_64 SysV transport for the v21 fenced prepare owner.
 * Policy, SQLite SQL/handles and all journal decisions execute in HIA.
 * The live Node callback is a borrowed external owner capability.
 * Independent GAS encodings are an authoring oracle, never a C carrier.
 */
.text
.hidden trnm_generation_fenced_prepare_v21_frame
.hidden trnm_generation_fenced_prepare_v21_fence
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

.globl trnm_generation_sqlite_fenced_prepare_v21
.type trnm_generation_sqlite_fenced_prepare_v21,@function
trnm_generation_sqlite_fenced_prepare_v21:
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
    jz .Lv21_public100
    cmpq $829, %r13
    jb .Lv21_public100
    cmpq $1340, %r13
    ja .Lv21_public100
    testq %r14, %r14
    jz .Lv21_public102
    cmpq $72, %rcx
    jb .Lv21_public102
    cmpq $0, 8(%rsp)
    je .Lv21_public100
    movq %r12, %rax
    addq %r13, %rax
    jc .Lv21_public100
    movq %r14, %rdx
    addq $72, %rdx
    jc .Lv21_public100
    cmpq %r14, %rax
    jbe .Lv21_allocate
    cmpq %r12, %rdx
    ja .Lv21_public100
.Lv21_allocate:
    movl $1, %edi
    movl $4703088, %esi
    call calloc@PLT
    testq %rax, %rax
    jz .Lv21_public104
    movq %rax, %r15
    /* Admit GP21 before any provider allocation or database operation. */
    movq %r12, %rdi
    movq %r13, %rsi
    leaq 327680(%r15), %rdx
    movl $1472, %ecx
    leaq 1441792(%r15), %r8
    movl $1048576, %r9d
    call trnm_generation_fenced_prepare_v21_frame@PLT
    movl $107, %ebp
    movq %rax, %rdx
    shrq $32, %rdx
    jnz .Lv21_publish
    movq %rax, %rbp
    testq %rbp, %rbp
    jnz .Lv21_publish
    leaq 4702880(%r15), %rdi
    leaq 327680(%r15), %rsi
    movl $204, %edx
    call memcpy@PLT
    subq $72, %r13
    leaq 4684572(%r15), %rdi
    leaq 327884(%r15), %rsi
    movq %r13, %rdx
    call memcpy@PLT
    leaq 327680(%r15), %rdi
    xorl %esi, %esi
    movl $1472, %edx
    call memset@PLT
    call trnm_task_provider_new@PLT
    movq %rax, %rbx
    movl $104, %ebp
    testq %rbx, %rbx
    jz .Lv21_publish
    movq %r15, %rdi
    movq %rbx, %rsi
    movq %r13, %rdx
    movq 0(%rsp), %rcx
    movq 8(%rsp), %r8
    call .Lv21_run
    movq %rax, %rbp
    movq %rbx, %rdi
    call trnm_task_provider_reset@PLT
    testq %rbp, %rbp
    jnz .Lv21_provider_free
    testq %rax, %rax
    jz .Lv21_provider_free
    movl $106, %ebp
.Lv21_provider_free:
    movq %rbx, %rdi
    call trnm_task_provider_free@PLT
.Lv21_publish:
    testq %rbp, %rbp
    jnz .Lv21_erase
    movq %r14, %rdi
    leaq 300160(%r15), %rsi
    movl $72, %edx
    call memcpy@PLT
.Lv21_erase:
    cld
    movq %r15, %rdi
    movl $4703088, %ecx
    xorl %eax, %eax
    rep stosb
    movq %r15, %rdi
    call free@PLT
    movq %rbp, %rax
    jmp .Lv21_public_return
.Lv21_public100:
    movl $100, %eax
    jmp .Lv21_public_return
.Lv21_public102:
    movl $102, %eax
    jmp .Lv21_public_return
.Lv21_public104:
    movl $104, %eax
.Lv21_public_return:
    addq $24, %rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    popq %rbp
    ret
.size trnm_generation_sqlite_fenced_prepare_v21,.-trnm_generation_sqlite_fenced_prepare_v21

/* Old owner phase >=4, or actual Replay COMMIT STEP issued (marker>=2). */
.type .Lv21_refusal,@function
.Lv21_refusal:
    movl $107, %eax
    cmpq $4, 1376256(%rdi)
    jae .Lv21_uncertain
    cmpq $2, 2493952(%rdi)
    jb .Lv21_refusal_return
.Lv21_uncertain:
    movl $106, %eax
.Lv21_refusal_return:
    ret
.size .Lv21_refusal,.-.Lv21_refusal

/* b, provider, captured input extent, Node context, Node callback.
 * Stack: 0 context; 8 callback; 16 action; 24 request extent.
 */
.type .Lv21_run,@function
.Lv21_run:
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
.Lv21_run_loop:
    cmpl $8, %ebx
    jae .Lv21_run_refuse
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
    jnz .Lv21_run_refuse
    cmpl $198, %eax
    jne .Lv21_run_terminal
    cmpq $0, 300024(%r12)
    jne .Lv21_run_refuse
    movq 300008(%r12), %rbp
    cmpq $1, %rbp
    jb .Lv21_run_refuse
    cmpq $6, %rbp
    ja .Lv21_run_refuse
    cmpq %rbp, 300000(%r12)
    jne .Lv21_run_refuse
    movq %rbp, 16(%rsp)
    movq 300016(%r12), %rax
    cmpq $17040, %rax
    ja .Lv21_run_refuse
    movq %rax, 24(%rsp)
    cmpq $2, %rbp
    je .Lv21_run_node
    testq %rax, %rax
    jz .Lv21_run_refuse
    cmpq $3, %rbp
    je .Lv21_run_owner
    cmpq $1, %rbp
    je .Lv21_run_initial
    cmpq $4, %rbp
    je .Lv21_run_rescan
    cmpq $5, %rbp
    je .Lv21_run_commit
    cmpq $188, %rax
    jne .Lv21_run_refuse
    movl $5, %edx
    jmp .Lv21_run_leaf
.Lv21_run_initial:
    cmpq $33, %rax
    jb .Lv21_run_refuse
    cmpq $544, %rax
    ja .Lv21_run_refuse
    movl $1, %edx
    jmp .Lv21_run_leaf
.Lv21_run_rescan:
    cmpq $188, %rax
    jne .Lv21_run_refuse
    movl $3, %edx
    jmp .Lv21_run_leaf
.Lv21_run_commit:
    cmpq $56, %rax
    jne .Lv21_run_refuse
    movl $6, %edx
.Lv21_run_leaf:
    movq %r12, %rdi
    movq %r13, %rsi
    leaq 303104(%r12), %rcx
    movq 24(%rsp), %r8
    call .Lv21_leaf
    testl %eax, %eax
    jz .Lv21_run_refuse
    cmpq $1, 16(%rsp)
    jne .Lv21_run_leaf_ready
    /* The first real BEGIN IMMEDIATE is still held. Fence before old step,
       make, clock, funding, claim, append or any public output. */
    leaq 2490368(%r12), %rdi
    movl $1048576, %esi
    leaq 4702880(%r12), %rdx
    movl $204, %ecx
    leaq 1441792(%r12), %r8
    movl $1048576, %r9d
    call trnm_generation_fenced_prepare_v21_fence@PLT
    movq %rax, %rdx
    shrq $32, %rdx
    jnz .Lv21_run_refuse
    testq %rax, %rax
    jnz .Lv21_run_return
    /* The frozen old owner receives the same zeroed scratch as V12. */
    leaq 1441792(%r12), %rdi
    xorl %esi, %esi
    movl $1048576, %edx
    call memset@PLT
.Lv21_run_leaf_ready:
    leaq 2490368(%r12), %r14
    movl $1048576, %r15d
    jmp .Lv21_run_loop
.Lv21_run_owner:
    leaq 4685840(%r12), %rdi
    leaq 303104(%r12), %rsi
    movq 24(%rsp), %rdx
    call memcpy@PLT
    movq %r12, %rdi
    movq %r13, %rsi
    movq 24(%rsp), %rdx
    call .Lv21_owner
    movq %rax, 1376504(%r12)
    leaq 1376256(%r12), %r14
    movl $65536, %r15d
    jmp .Lv21_run_loop
.Lv21_run_node:
    movq 300040(%r12), %rsi
    cmpq $1, %rsi
    je .Lv21_run_clock
    cmpq $2, %rsi
    je .Lv21_run_funding
    cmpq $3, %rsi
    jne .Lv21_run_refuse
    cmpq $601, 24(%rsp)
    jne .Lv21_run_refuse
    jmp .Lv21_run_callback
.Lv21_run_clock:
    cmpq $0, 24(%rsp)
    jne .Lv21_run_refuse
    jmp .Lv21_run_callback
.Lv21_run_funding:
    cmpq $33, 24(%rsp)
    jne .Lv21_run_refuse
.Lv21_run_callback:
    movq 0(%rsp), %rdi
    leaq 303104(%r12), %rdx
    movq 24(%rsp), %rcx
    leaq 3639332(%r12), %r8
    movl $1045240, %r9d
    call *8(%rsp)
    cmpq $8, %rax
    jb .Lv21_run_refuse
    cmpq $1045240, %rax
    ja .Lv21_run_refuse
    movq %rax, %r15
    leaq 3639332(%r12), %r14
    jmp .Lv21_run_loop
.Lv21_run_terminal:
    cmpq $7, 300000(%r12)
    jne .Lv21_run_refuse
    cmpq $0, 300008(%r12)
    jne .Lv21_run_refuse
    cmpq $0, 300016(%r12)
    jne .Lv21_run_refuse
    movl %eax, %eax
    cmpq %rax, 300032(%r12)
    jne .Lv21_run_refuse
    testq %rax, %rax
    jnz .Lv21_run_terminal_error
    cmpq $72, 300024(%r12)
    jne .Lv21_run_refuse
    jmp .Lv21_run_return
.Lv21_run_terminal_error:
    cmpq $0, 300024(%r12)
    jne .Lv21_run_refuse
    jmp .Lv21_run_return
.Lv21_run_refuse:
    movq %r12, %rdi
    call .Lv21_refusal
.Lv21_run_return:
    addq $40, %rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    popq %rbp
    ret
.size .Lv21_run,.-.Lv21_run

/* Frozen v3 write-owner controller. The first real action1 request must match
 * the actual journal/path already opened by this invocation; then the existing
 * real held snapshot is fed back without clearing it or reopening a database.
 */
.type .Lv21_owner,@function
.Lv21_owner:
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
.Lv21_owner_loop:
    cmpl $7, %ebx
    jae .Lv21_owner_exhausted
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
    jb .Lv21_owner_refusal_ready
    movl $106, %ebp
.Lv21_owner_refusal_ready:
    movq %rax, %rdx
    shrq $32, %rdx
    jnz .Lv21_owner_refuse
    cmpl $198, %eax
    jne .Lv21_owner_terminal
    cmpq $0, 1376280(%r12)
    jne .Lv21_owner_refuse
    movq 1376264(%r12), %rdx
    cmpq $1, %rdx
    jb .Lv21_owner_refuse
    cmpq $5, %rdx
    ja .Lv21_owner_refuse
    movq %rdx, 0(%rsp)
    movq 1376272(%r12), %r8
    testq %r8, %r8
    jz .Lv21_owner_refuse
    cmpq $17116, %r8
    ja .Lv21_owner_refuse
    cmpq $1, %rdx
    je .Lv21_owner_initial
    movq %r12, %rdi
    movq %r13, %rsi
    leaq 1409024(%r12), %rcx
    call .Lv21_leaf
    testl %eax, %eax
    jz .Lv21_owner_leaf_refuse
    movq 0(%rsp), %rax
    cmpq $3, %rax
    je .Lv21_owner_scan
    cmpq $5, %rax
    je .Lv21_owner_scan
    leaq 3538944(%r12), %r14
    movl $65536, %r15d
    jmp .Lv21_owner_loop
.Lv21_owner_initial:
    cmpl $1, %ebx
    jne .Lv21_owner_refuse
    cmpq $33, %r8
    jb .Lv21_owner_refuse
    cmpq $544, %r8
    ja .Lv21_owner_refuse
    cmpq %r8, 300232(%r12)
    jne .Lv21_owner_refuse
    leaq 1409024(%r12), %rsi
    leaq 302080(%r12), %rdi
    movq %r8, %rcx
    cld
    repe cmpsb
    jne .Lv21_owner_refuse
.Lv21_owner_scan:
    leaq 2490368(%r12), %r14
    movl $1048576, %r15d
    jmp .Lv21_owner_loop
.Lv21_owner_terminal:
    testl %eax, %eax
    jnz .Lv21_owner_terminal_error
    cmpq $6, 1376256(%r12)
    jne .Lv21_owner_refuse
    cmpq $40, 1376280(%r12)
    jne .Lv21_owner_refuse
    jmp .Lv21_owner_return
.Lv21_owner_terminal_error:
    cmpq $0, 1376280(%r12)
    jne .Lv21_owner_refuse
    jmp .Lv21_owner_return
.Lv21_owner_leaf_refuse:
    movl $107, %eax
    cmpq $4, 0(%rsp)
    jb .Lv21_owner_return
    movl $106, %eax
    jmp .Lv21_owner_return
.Lv21_owner_exhausted:
    movl $107, %ebp
    cmpq $4, 1376256(%r12)
    jb .Lv21_owner_refuse
    movl $106, %ebp
.Lv21_owner_refuse:
    movq %rbp, %rax
.Lv21_owner_return:
    addq $24, %rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    popq %rbp
    ret
.size .Lv21_owner,.-.Lv21_owner

/* b, provider, physical mode, initial raw, initial extent.
 * Modes1..5 preserve the old v4/v7 leaf contract. Mode6 is the new real
 * Replay COMMIT continuation (four HIA invocations and no CLOSE request).
 * Stack: raw0, extent8, calls16, phase24, opcode32, width40, budget48.
 */
.type .Lv21_leaf,@function
.Lv21_leaf:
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
    jz .Lv21_leaf_refuse
    cmpq $17116, %r8
    ja .Lv21_leaf_refuse
    cmpq $1, %r14
    jb .Lv21_leaf_refuse
    cmpq $6, %r14
    ja .Lv21_leaf_refuse
    movq $196736, 48(%rsp)
    cmpq $1, %r14
    je .Lv21_leaf_scan
    cmpq $3, %r14
    je .Lv21_leaf_scan
    cmpq $5, %r14
    je .Lv21_leaf_scan
    cmpq $6, %r14
    je .Lv21_leaf_commit
    leaq 3538944(%r12), %r15
    movl $65536, %ebp
    leaq trnm_generation_prepare_v12_append(%rip), %rbx
    jmp .Lv21_leaf_copy
.Lv21_leaf_commit:
    movq $4, 48(%rsp)
    leaq 2490368(%r12), %r15
    movl $1048576, %ebp
    leaq trnm_generation_prepare_v12_replay_commit(%rip), %rbx
    jmp .Lv21_leaf_copy
.Lv21_leaf_scan:
    leaq 2490368(%r12), %r15
    movl $1048576, %ebp
    leaq trnm_generation_prepare_v12_snapshot(%rip), %rbx
.Lv21_leaf_copy:
    leaq 3605808(%r12), %rdi
    movq 0(%rsp), %rsi
    movq 8(%rsp), %rdx
    call memcpy@PLT
    leaq 3605808(%r12), %rax
    movq %rax, 0(%rsp)
    cmpq $1, %r14
    je .Lv21_leaf_clear
    cmpq $2, %r14
    jne .Lv21_leaf_work
.Lv21_leaf_clear:
    movq %r15, %rdi
    xorl %esi, %esi
    movq %rbp, %rdx
    call memset@PLT
.Lv21_leaf_work:
    leaq 3604480(%r12), %rdi
    xorl %esi, %esi
    movl $1328, %edx
    call memset@PLT
    movq $0, 16(%rsp)
.Lv21_leaf_loop:
    movq 48(%rsp), %rax
    cmpq %rax, 16(%rsp)
    jae .Lv21_leaf_refuse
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
    jnz .Lv21_leaf_refuse
    cmpl $198, %eax
    je .Lv21_leaf_pending
    movl %eax, %eax
    movq %rax, 248(%r15)
    movl $1, %eax
    jmp .Lv21_leaf_return
.Lv21_leaf_pending:
    movq 0(%r15), %rax
    movq %rax, 24(%rsp)
    movq 8(%r15), %rax
    movq %rax, 32(%rsp)
    movq 16(%r15), %rax
    movq %rax, 40(%rsp)
    cmpq $0, 24(%r15)
    jne .Lv21_leaf_refuse
    movq %r14, %rdi
    movq 32(%rsp), %rsi
    call .Lv21_opcode
    testl %eax, %eax
    jz .Lv21_leaf_refuse
    movq 40(%rsp), %rdx
    cmpq $8, %rdx
    jb .Lv21_leaf_refuse
    cmpq $16408, %rdx
    ja .Lv21_leaf_refuse
    movq %rbp, %rax
    subq $256, %rax
    cmpq %rax, %rdx
    ja .Lv21_leaf_refuse
    movq %r13, %rdi
    movq 32(%rsp), %rsi
    leaq 256(%r15), %rdx
    movq 40(%rsp), %rcx
    leaq 3622924(%r12), %r8
    movl $16408, %r9d
    call trnm_task_provider@PLT
    cmpq $24, %rax
    jb .Lv21_leaf_refuse
    cmpq $16408, %rax
    ja .Lv21_leaf_refuse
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
    jmp .Lv21_leaf_loop
.Lv21_leaf_refuse:
    xorl %eax, %eax
.Lv21_leaf_return:
    addq $72, %rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    popq %rbp
    ret
.size .Lv21_leaf,.-.Lv21_leaf

/* Original mode-specific opcodes; the new COMMIT mode6 only permits5/7/9. */
.type .Lv21_opcode,@function
.Lv21_opcode:
    cmpq $5, %rsi
    je .Lv21_opcode_yes
    cmpq $7, %rsi
    je .Lv21_opcode_yes
    cmpq $9, %rsi
    je .Lv21_opcode_yes
    cmpq $1, %rdi
    je .Lv21_opcode_one
    cmpq $2, %rdi
    je .Lv21_opcode_two
    cmpq $3, %rdi
    je .Lv21_opcode_read
    cmpq $5, %rdi
    je .Lv21_opcode_five
.Lv21_opcode_no:
    xorl %eax, %eax
    ret
.Lv21_opcode_one:
    cmpq $2, %rsi
    je .Lv21_opcode_yes
    cmpq $4, %rsi
    je .Lv21_opcode_yes
    cmpq $15, %rsi
    je .Lv21_opcode_yes
    jmp .Lv21_opcode_read
.Lv21_opcode_two:
    cmpq $6, %rsi
    je .Lv21_opcode_yes
    cmpq $10, %rsi
    je .Lv21_opcode_yes
    jmp .Lv21_opcode_no
.Lv21_opcode_five:
    cmpq $3, %rsi
    je .Lv21_opcode_yes
.Lv21_opcode_read:
    cmpq $8, %rsi
    jne .Lv21_opcode_no
.Lv21_opcode_yes:
    movl $1, %eax
    ret
.size .Lv21_opcode,.-.Lv21_opcode
.section .note.GNU-stack,"",@progbits
