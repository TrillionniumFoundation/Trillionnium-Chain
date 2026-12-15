/* Hand-authored Linux x86-64 SysV carrier for the unchanged v4 existing-journal
 * operation. The frozen carrier.c is a semantic reference, never compiled here.
 * HIA owns policy, SQL, actual-handle transfer, replay and publication decisions.
 * All byte offsets are the exact original uint8_t-array layout. */
.text
.hidden trnm_generation_owner_v7_step
.hidden trnm_generation_owner_v7_snapshot
.hidden trnm_generation_owner_v7_append
.hidden trnm_task_provider_new
.hidden trnm_task_provider
.hidden trnm_task_provider_reset
.hidden trnm_task_provider_free
.ifdef TRNM_GENERATION_OWNER_OBSERVER
.hidden trnm_generation_owner_v3_observe
.endif

.globl trnm_generation_sqlite_owner_v7
.type trnm_generation_sqlite_owner_v7,@function
trnm_generation_sqlite_owner_v7:
    pushq %rbp
    pushq %rbx
    pushq %r12
    pushq %r13
    pushq %r14
    pushq %r15
    subq $8, %rsp
    movq %rdi, %r12
    movq %rsi, %r13
    movq %rdx, %r14
    testq %r12, %r12
    jz .Lv7_public100
    testq %r13, %r13
    jz .Lv7_public100
    cmpq $17040, %r13
    ja .Lv7_public100
    testq %r14, %r14
    jz .Lv7_public102
    cmpq $40, %rcx
    jb .Lv7_public102
    movq %r12, %rax
    addq %r13, %rax
    jc .Lv7_public100
    movq %r14, %rdx
    addq $40, %rdx
    jc .Lv7_public100
    cmpq %r14, %rax
    jbe .Lv7_allocate
    cmpq %r12, %rdx
    ja .Lv7_public100
.Lv7_allocate:
    movl $1, %edi
    movl $2280116, %esi
    call calloc@PLT
    testq %rax, %rax
    jz .Lv7_public104
    movq %rax, %r15
    leaq 2263076(%r15), %rdi
    movq %r12, %rsi
    movq %r13, %rdx
    call memcpy@PLT
    call trnm_task_provider_new@PLT
    movq %rax, %rbx
    movl $104, %ebp
    testq %rbx, %rbx
    jz .Lv7_publish
    movq %r15, %rdi
    movq %rbx, %rsi
    movq %r13, %rdx
    call .Lv7_run
    movq %rax, %rbp
    movq %rbx, %rdi
    call trnm_task_provider_reset@PLT
    testq %rbp, %rbp
    jnz .Lv7_provider_free
    testq %rax, %rax
    jz .Lv7_provider_free
    movl $106, %ebp
.Lv7_provider_free:
    movq %rbx, %rdi
    call trnm_task_provider_free@PLT
.Lv7_publish:
    testq %rbp, %rbp
    jnz .Lv7_erase
    movq %r14, %rdi
    leaq 60000(%r15), %rsi
    movl $40, %edx
    call memcpy@PLT
.Lv7_erase:
    cld
    movq %r15, %rdi
    movl $2280116, %ecx
    xorl %eax, %eax
    rep stosb
    movq %r15, %rdi
    call free@PLT
    movq %rbp, %rax
    jmp .Lv7_public_return
.Lv7_public100:
    movl $100, %eax
    jmp .Lv7_public_return
.Lv7_public102:
    movl $102, %eax
    jmp .Lv7_public_return
.Lv7_public104:
    movl $104, %eax
.Lv7_public_return:
    addq $8, %rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    popq %rbp
    ret
.size trnm_generation_sqlite_owner_v7,.-trnm_generation_sqlite_owner_v7

/* b/provider/length; all seven original coordinator invocations. */
.type .Lv7_run,@function
.Lv7_run:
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
    leaq 2263076(%r12), %r14
    xorl %ebx, %ebx
.Lv7_run_loop:
    cmpl $7, %ebx
    jae .Lv7_run_exhausted
    movq %r14, %rdi
    movq %r15, %rsi
    movq %r12, %rdx
    movl $65536, %ecx
    leaq 65536(%r12), %r8
    movl $1048576, %r9d
    call trnm_generation_owner_v7_step@PLT
    incl %ebx
    movl $107, %ebp
    cmpq $4, 0(%r12)
    jb .Lv7_run_refusal_ready
    movl $106, %ebp
.Lv7_run_refusal_ready:
    movq %rax, %rdx
    shrq $32, %rdx
    jnz .Lv7_run_refuse
    cmpl $198, %eax
    jne .Lv7_run_terminal
    cmpq $0, 24(%r12)
    jne .Lv7_run_refuse
    movq 8(%r12), %rdx
    cmpq $1, %rdx
    jb .Lv7_run_refuse
    cmpq $5, %rdx
    ja .Lv7_run_refuse
    movq %rdx, 0(%rsp)
    movq 16(%r12), %rcx
    testq %rcx, %rcx
    jz .Lv7_run_refuse
    cmpq $17116, %rcx
    ja .Lv7_run_refuse
    movq %r12, %rdi
    movq %r13, %rsi
    call .Lv7_leaf
    testl %eax, %eax
    jz .Lv7_run_leaf_refuse
    movq 0(%rsp), %rax
    cmpq $1, %rax
    je .Lv7_run_scan
    cmpq $3, %rax
    je .Lv7_run_scan
    cmpq $5, %rax
    je .Lv7_run_scan
    leaq 2162688(%r12), %r14
    movl $65536, %r15d
    jmp .Lv7_run_loop
.Lv7_run_scan:
    leaq 1114112(%r12), %r14
    movl $1048576, %r15d
    jmp .Lv7_run_loop
.Lv7_run_terminal:
    testl %eax, %eax
    jnz .Lv7_run_terminal_error
    cmpq $6, 0(%r12)
    jne .Lv7_run_refuse
    cmpq $40, 24(%r12)
    jne .Lv7_run_refuse
    jmp .Lv7_run_return
.Lv7_run_terminal_error:
    cmpq $0, 24(%r12)
    jne .Lv7_run_refuse
    jmp .Lv7_run_return
.Lv7_run_leaf_refuse:
    movl $107, %eax
    cmpq $4, 0(%rsp)
    jb .Lv7_run_return
    movl $106, %eax
    jmp .Lv7_run_return
.Lv7_run_exhausted:
    movl $107, %ebp
    cmpq $4, 0(%r12)
    jb .Lv7_run_refuse
    movl $106, %ebp
.Lv7_run_refuse:
    movq %rbp, %rax
.Lv7_run_return:
    addq $24, %rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    popq %rbp
    ret
.size .Lv7_run,.-.Lv7_run

/* b/provider/action/n. Stack retains actual continuation data across every call:
 * 0 raw, 8 n, 16 calls, 24 phase, 32 opcode, 40 request width.
 * r15 state, rbp capacity, rbx actual selected HIA step address. */
.type .Lv7_leaf,@function
.Lv7_leaf:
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
    movq %rcx, 8(%rsp)
    cmpq $1, %r14
    je .Lv7_leaf_scan
    cmpq $3, %r14
    je .Lv7_leaf_scan
    cmpq $5, %r14
    je .Lv7_leaf_scan
    leaq 2162688(%r12), %r15
    movl $65536, %ebp
    leaq trnm_generation_owner_v7_append(%rip), %rbx
    jmp .Lv7_leaf_copy
.Lv7_leaf_scan:
    leaq 1114112(%r12), %r15
    movl $1048576, %ebp
    leaq trnm_generation_owner_v7_snapshot(%rip), %rbx
.Lv7_leaf_copy:
    leaq 2229552(%r12), %rdi
    movq %rdi, 0(%rsp)
    leaq 32768(%r12), %rsi
    movq 8(%rsp), %rdx
    call memcpy@PLT
    cmpq $1, %r14
    je .Lv7_leaf_clear
    cmpq $2, %r14
    jne .Lv7_leaf_work
.Lv7_leaf_clear:
    movq %r15, %rdi
    xorl %esi, %esi
    movq %rbp, %rdx
    call memset@PLT
.Lv7_leaf_work:
    leaq 2228224(%r12), %rdi
    xorl %esi, %esi
    movl $1328, %edx
    call memset@PLT
    movq $0, 16(%rsp)
.Lv7_leaf_loop:
    cmpq $196736, 16(%rsp)
    jae .Lv7_leaf_refuse
    movq 0(%rsp), %rdi
    movq 8(%rsp), %rsi
    movq %r15, %rdx
    movq %rbp, %rcx
    leaq 2228224(%r12), %r8
    movl $1328, %r9d
    call *%rbx
    incq 16(%rsp)
    movq %rax, %rdx
    shrq $32, %rdx
    jnz .Lv7_leaf_refuse
    cmpl $198, %eax
    je .Lv7_leaf_pending
    movl %eax, %eax
    movq %rax, 248(%r15)
    movl $1, %eax
    jmp .Lv7_leaf_return
.Lv7_leaf_pending:
    movq 0(%r15), %rax
    movq %rax, 24(%rsp)
    movq 8(%r15), %rax
    movq %rax, 32(%rsp)
    movq 16(%r15), %rax
    movq %rax, 40(%rsp)
    cmpq $0, 24(%r15)
    jne .Lv7_leaf_refuse
    movq %r14, %rdi
    movq 32(%rsp), %rsi
    call .Lv7_opcode
    testl %eax, %eax
    jz .Lv7_leaf_refuse
    movq 40(%rsp), %rdx
    cmpq $8, %rdx
    jb .Lv7_leaf_refuse
    cmpq $16408, %rdx
    ja .Lv7_leaf_refuse
    movq %rbp, %rax
    subq $256, %rax
    cmpq %rax, %rdx
    ja .Lv7_leaf_refuse
    movq %r13, %rdi
    movq 32(%rsp), %rsi
    leaq 256(%r15), %rdx
    movq 40(%rsp), %rcx
    leaq 2246668(%r12), %r8
    movl $16408, %r9d
    call trnm_task_provider@PLT
    cmpq $24, %rax
    jb .Lv7_leaf_refuse
    cmpq $16408, %rax
    ja .Lv7_leaf_refuse
    movq %rax, 8(%rsp)
.ifdef TRNM_GENERATION_OWNER_OBSERVER
    movq %r14, %rdi
    movq 24(%rsp), %rsi
    movq 32(%rsp), %rdx
    movq %rax, %rcx
    leaq 2246668(%r12), %r8
    call trnm_generation_owner_v3_observe@PLT
.endif
    leaq 2246668(%r12), %rax
    movq %rax, 0(%rsp)
    jmp .Lv7_leaf_loop
.Lv7_leaf_refuse:
    xorl %eax, %eax
.Lv7_leaf_return:
    addq $72, %rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    popq %rbp
    ret
.size .Lv7_leaf,.-.Lv7_leaf

/* Exact v4 opcode roster, including busy_timeout only during action one. */
.type .Lv7_opcode,@function
.Lv7_opcode:
    cmpq $5, %rsi
    je .Lv7_opcode_yes
    cmpq $7, %rsi
    je .Lv7_opcode_yes
    cmpq $9, %rsi
    je .Lv7_opcode_yes
    cmpq $1, %rdi
    je .Lv7_opcode_one
    cmpq $2, %rdi
    je .Lv7_opcode_two
    cmpq $3, %rdi
    je .Lv7_opcode_read
    cmpq $5, %rdi
    je .Lv7_opcode_five
.Lv7_opcode_no:
    xorl %eax, %eax
    ret
.Lv7_opcode_one:
    cmpq $2, %rsi
    je .Lv7_opcode_yes
    cmpq $4, %rsi
    je .Lv7_opcode_yes
    cmpq $15, %rsi
    je .Lv7_opcode_yes
    jmp .Lv7_opcode_read
.Lv7_opcode_two:
    cmpq $6, %rsi
    je .Lv7_opcode_yes
    cmpq $10, %rsi
    je .Lv7_opcode_yes
    jmp .Lv7_opcode_no
.Lv7_opcode_five:
    cmpq $3, %rsi
    je .Lv7_opcode_yes
.Lv7_opcode_read:
    cmpq $8, %rsi
    jne .Lv7_opcode_no
.Lv7_opcode_yes:
    movl $1, %eax
    ret
.size .Lv7_opcode,.-.Lv7_opcode
.section .note.GNU-stack,"",@progbits
