/* Source-auditable SysV x86-64 carrier for the v5 journal state machines.
 *
 * The runtime object is emitted by carrier[_observed]_emitter.hepta.  This
 * assembly is an independent authoring/readback reference; it is never linked
 * in place of the HIA-emitted object.
 *
 * Every branch below follows generation_sqlite_owner_v5/carrier.c.  In
 * particular the initializer's real COMMIT marker changes mechanical refusal
 * to uncertainty, and publication follows reset/free of the exact provider.
 */
.text

/* Exact byte-array layout of the frozen v5 private_buffers.  Unaligned words
 * deliberately use x86-64's ordinary little-endian unaligned loads/stores. */
.set V6_OWNER,           0
.set V6_WORK,            65536
.set V6_SNAPSHOT,        1114112
.set V6_APPEND,          2162688
.set V6_LEAF_WORK,       2228224
.set V6_LEAF_INPUT,      2229552
.set V6_RESPONSE,        2246668
.set V6_INPUT,           2263076
.set V6_STAGE,           2280116
.set V6_STAGE_WORK,      2345652
.set V6_SOURCE,          2346980
.set V6_INITIALIZER,     2363988
.set V6_INITIALIZER_WORK,2372180
.set V6_BYTES,           2380372

.set OWNER,             65536
.set SNAPSHOT,          1048576
.set WORK,              1328
.set INPUT,             17040
.set REQUEST,           17116
.set RESPONSE,          16408
.set INITIAL,           8192
.set SOURCE,            17008
.set PUBLISHED,         72
.set PENDING,           198

.hidden trnm_generation_owner_v6_stage
.hidden trnm_generation_owner_v6_initialize
.hidden trnm_generation_owner_v6_step
.hidden trnm_generation_owner_v6_snapshot
.hidden trnm_generation_owner_v6_append
.hidden trnm_task_provider_new
.hidden trnm_task_provider
.hidden trnm_task_provider_reset
.hidden trnm_task_provider_free
.ifdef TRNM_GENERATION_OWNER_OBSERVER
.hidden trnm_generation_owner_v3_observe
.endif

/* Six pushes and 8 + a multiple of 16 local bytes align RSP to 16 before
 * every call.  All six callee-saved registers are restored on every exit. */
.macro ENTER locals=0
    pushq %rbp
    movq %rsp, %rbp
    pushq %rbx
    pushq %r12
    pushq %r13
    pushq %r14
    pushq %r15
    subq $(8 + \locals), %rsp
.endm
.macro LEAVE locals=0
    addq $(8 + \locals), %rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    popq %rbp
    ret
.endm

/* Pure opcode(action, op), exactly the frozen action-specific roster. */
.type .Lv6_opcode,@function
.Lv6_opcode:
    cmpq $5, %rsi
    je .Lv6_opcode_yes
    cmpq $7, %rsi
    je .Lv6_opcode_yes
    cmpq $9, %rsi
    je .Lv6_opcode_yes
    cmpq $1, %rdi
    je .Lv6_opcode_eight
    cmpq $2, %rdi
    je .Lv6_opcode_bind
    cmpq $3, %rdi
    je .Lv6_opcode_eight
    cmpq $5, %rdi
    jne .Lv6_opcode_no
    cmpq $3, %rsi
    je .Lv6_opcode_yes
.Lv6_opcode_eight:
    cmpq $8, %rsi
    je .Lv6_opcode_yes
.Lv6_opcode_no:
    xorl %eax, %eax
    ret
.Lv6_opcode_bind:
    cmpq $6, %rsi
    je .Lv6_opcode_yes
    cmpq $10, %rsi
    jne .Lv6_opcode_no
.Lv6_opcode_yes:
    movl $1, %eax
    ret
.size .Lv6_opcode, .-.Lv6_opcode

/* leaf(buffers, provider, action, n) -> mechanical continuation success. */
.type .Lv6_leaf,@function
.Lv6_leaf:
    ENTER 64
    movq %rdi, %rbx
    movq %rsi, %r12
    movq %rdx, %r13
    movq %rcx, 8(%rsp)
    leaq V6_LEAF_INPUT(%rbx), %rax
    movq %rax, 0(%rsp)
    leaq V6_APPEND(%rbx), %r14
    leaq trnm_generation_owner_v6_append(%rip), %r15
    movq $OWNER, 16(%rsp)
    cmpq $1, %r13
    je .Lv6_leaf_scan
    cmpq $3, %r13
    je .Lv6_leaf_scan
    cmpq $5, %r13
    jne .Lv6_leaf_copy
.Lv6_leaf_scan:
    leaq V6_SNAPSHOT(%rbx), %r14
    leaq trnm_generation_owner_v6_snapshot(%rip), %r15
    movq $SNAPSHOT, 16(%rsp)
.Lv6_leaf_copy:
    cmpq $1, %r13
    jne .Lv6_leaf_copy_owner
    cmpq $33, 8(%rsp)
    jb .Lv6_leaf_no
    cmpq $544, 8(%rsp)
    ja .Lv6_leaf_no
    cmpq $(REQUEST - INITIAL), 8(%rsp)
    ja .Lv6_leaf_no
    leaq V6_LEAF_INPUT(%rbx), %rdi
    leaq V6_INITIALIZER(%rbx), %rsi
    movl $INITIAL, %edx
    call memcpy@PLT
    leaq (V6_LEAF_INPUT + INITIAL)(%rbx), %rdi
    leaq (V6_OWNER + 32768)(%rbx), %rsi
    movq 8(%rsp), %rdx
    call memcpy@PLT
    addq $INITIAL, 8(%rsp)
    jmp .Lv6_leaf_clear_state
.Lv6_leaf_copy_owner:
    leaq V6_LEAF_INPUT(%rbx), %rdi
    leaq (V6_OWNER + 32768)(%rbx), %rsi
    movq 8(%rsp), %rdx
    call memcpy@PLT
    cmpq $2, %r13
    jne .Lv6_leaf_clear_work
.Lv6_leaf_clear_state:
    movq %r14, %rdi
    xorl %esi, %esi
    movq 16(%rsp), %rdx
    call memset@PLT
.Lv6_leaf_clear_work:
    leaq V6_LEAF_WORK(%rbx), %rdi
    xorl %esi, %esi
    movl $WORK, %edx
    call memset@PLT
    movq $0, 24(%rsp)
.Lv6_leaf_loop:
    cmpq $196736, 24(%rsp)
    jae .Lv6_leaf_no
    movq 0(%rsp), %rdi
    movq 8(%rsp), %rsi
    movq %r14, %rdx
    movq 16(%rsp), %rcx
    leaq V6_LEAF_WORK(%rbx), %r8
    movl $WORK, %r9d
    call *%r15
    movq %rax, %rdx
    shrq $32, %rdx
    jnz .Lv6_leaf_no
    cmpl $PENDING, %eax
    jne .Lv6_leaf_terminal
    cmpq $0, 24(%r14)
    jne .Lv6_leaf_no
    movq 0(%r14), %rax
    movq %rax, 32(%rsp)
    movq 16(%r14), %rax
    movq %rax, 40(%rsp)
    movq %r13, %rdi
    movq 8(%r14), %rsi
    movq %rsi, 48(%rsp)
    call .Lv6_opcode
    testl %eax, %eax
    jz .Lv6_leaf_no
    movq 40(%rsp), %rcx
    cmpq $8, %rcx
    jb .Lv6_leaf_no
    cmpq $RESPONSE, %rcx
    ja .Lv6_leaf_no
    movq 16(%rsp), %rax
    subq $256, %rax
    cmpq %rax, %rcx
    ja .Lv6_leaf_no
    movq %r12, %rdi
    movq 48(%rsp), %rsi
    leaq 256(%r14), %rdx
    leaq V6_RESPONSE(%rbx), %r8
    movl $RESPONSE, %r9d
    call trnm_task_provider
    cmpq $24, %rax
    jb .Lv6_leaf_no
    cmpq $RESPONSE, %rax
    ja .Lv6_leaf_no
    movq %rax, 8(%rsp)
.ifdef TRNM_GENERATION_OWNER_OBSERVER
    movq %r13, %rdi
    movq 32(%rsp), %rsi
    movq 48(%rsp), %rdx
    movq %rax, %rcx
    leaq V6_RESPONSE(%rbx), %r8
    call trnm_generation_owner_v3_observe
.endif
    leaq V6_RESPONSE(%rbx), %rax
    movq %rax, 0(%rsp)
    addq $1, 24(%rsp)
    jmp .Lv6_leaf_loop
.Lv6_leaf_terminal:
    movq %rax, 248(%r14)
    movl $1, %eax
    jmp .Lv6_leaf_done
.Lv6_leaf_no:
    xorl %eax, %eax
.Lv6_leaf_done:
    LEAVE 64
.size .Lv6_leaf, .-.Lv6_leaf

/* run_owner(buffers, provider, input_length), original v3 owner protocol. */
.type .Lv6_run_owner,@function
.Lv6_run_owner:
    ENTER 32
    movq %rdi, %rbx
    movq %rsi, %r12
    leaq V6_INPUT(%rbx), %r13
    movq %rdx, %r14
    xorl %r15d, %r15d
.Lv6_owner_loop:
    cmpq $7, %r15
    jae .Lv6_owner_current_refusal
    movq %r13, %rdi
    movq %r14, %rsi
    leaq V6_OWNER(%rbx), %rdx
    movl $OWNER, %ecx
    leaq V6_WORK(%rbx), %r8
    movl $SNAPSHOT, %r9d
    call trnm_generation_owner_v6_step
    movq %rax, 0(%rsp)
    movl $107, %edx
    cmpq $4, (V6_OWNER + 0)(%rbx)
    jb .Lv6_owner_refusal_saved
    movl $106, %edx
.Lv6_owner_refusal_saved:
    movq %rdx, 8(%rsp)
    shrq $32, %rax
    jnz .Lv6_owner_saved_refusal
    movq 0(%rsp), %rax
    cmpl $PENDING, %eax
    je .Lv6_owner_pending
    testl %eax, %eax
    jnz .Lv6_owner_terminal_error
    cmpq $6, (V6_OWNER + 0)(%rbx)
    jne .Lv6_owner_saved_refusal
    cmpq $40, (V6_OWNER + 24)(%rbx)
    jne .Lv6_owner_saved_refusal
    jmp .Lv6_owner_done
.Lv6_owner_terminal_error:
    cmpq $0, (V6_OWNER + 24)(%rbx)
    jne .Lv6_owner_saved_refusal
    jmp .Lv6_owner_done
.Lv6_owner_pending:
    cmpq $0, (V6_OWNER + 24)(%rbx)
    jne .Lv6_owner_saved_refusal
    movq (V6_OWNER + 8)(%rbx), %rdx
    movq (V6_OWNER + 16)(%rbx), %rcx
    cmpq $1, %rdx
    jb .Lv6_owner_saved_refusal
    cmpq $5, %rdx
    ja .Lv6_owner_saved_refusal
    testq %rcx, %rcx
    jz .Lv6_owner_saved_refusal
    cmpq $REQUEST, %rcx
    ja .Lv6_owner_saved_refusal
    movq %rdx, 16(%rsp)
    movq %rcx, 24(%rsp)
    movq %rbx, %rdi
    movq %r12, %rsi
    call .Lv6_leaf
    testl %eax, %eax
    jz .Lv6_owner_leaf_refusal
    leaq V6_APPEND(%rbx), %r13
    movl $OWNER, %r14d
    movq 16(%rsp), %rax
    cmpq $1, %rax
    je .Lv6_owner_scan
    cmpq $3, %rax
    je .Lv6_owner_scan
    cmpq $5, %rax
    jne .Lv6_owner_next
.Lv6_owner_scan:
    leaq V6_SNAPSHOT(%rbx), %r13
    movl $SNAPSHOT, %r14d
.Lv6_owner_next:
    addq $1, %r15
    jmp .Lv6_owner_loop
.Lv6_owner_leaf_refusal:
    movl $107, %eax
    cmpq $4, 16(%rsp)
    jb .Lv6_owner_done
    movl $106, %eax
    jmp .Lv6_owner_done
.Lv6_owner_current_refusal:
    movl $107, %eax
    cmpq $4, (V6_OWNER + 0)(%rbx)
    jb .Lv6_owner_done
    movl $106, %eax
    jmp .Lv6_owner_done
.Lv6_owner_saved_refusal:
    movq 8(%rsp), %rax
.Lv6_owner_done:
    LEAVE 32
.size .Lv6_run_owner, .-.Lv6_run_owner

/* stage_refusal(buffers): real init COMMIT or outer stage 2 is uncertainty. */
.type .Lv6_stage_refusal,@function
.Lv6_stage_refusal:
    movl $106, %eax
    cmpq $0, (V6_INITIALIZER + 3072)(%rdi)
    jne .Lv6_stage_refusal_done
    cmpq $2, (V6_STAGE + 0)(%rdi)
    jae .Lv6_stage_refusal_done
    movl $107, %eax
.Lv6_stage_refusal_done:
    ret
.size .Lv6_stage_refusal, .-.Lv6_stage_refusal

/* initialize(buffers, provider, n), retaining the actual initialized handle. */
.type .Lv6_initialize,@function
.Lv6_initialize:
    ENTER 32
    movq %rdi, %rbx
    movq %rsi, %r12
    leaq (V6_STAGE + 32768)(%rbx), %r13
    movq %rdx, %r14
    xorl %r15d, %r15d
    cmpq $101, %r14
    jb .Lv6_initialize_no
    cmpq $612, %r14
    ja .Lv6_initialize_no
.Lv6_initialize_loop:
    cmpq $100, %r15
    jae .Lv6_initialize_no
    movq %r13, %rdi
    movq %r14, %rsi
    leaq V6_INITIALIZER(%rbx), %rdx
    movl $INITIAL, %ecx
    leaq V6_INITIALIZER_WORK(%rbx), %r8
    movl $INITIAL, %r9d
    call trnm_generation_owner_v6_initialize
    movq %rax, %rdx
    shrq $32, %rdx
    jnz .Lv6_initialize_no
    cmpl $PENDING, %eax
    jne .Lv6_initialize_terminal
    cmpq $0, (V6_INITIALIZER + 24)(%rbx)
    jne .Lv6_initialize_no
    movq (V6_INITIALIZER + 0)(%rbx), %rax
    movq %rax, 0(%rsp)
    movq (V6_INITIALIZER + 8)(%rbx), %rsi
    movq %rsi, 8(%rsp)
    movq (V6_INITIALIZER + 16)(%rbx), %rcx
    movq %rcx, 16(%rsp)
    cmpq $8, %rcx
    jb .Lv6_initialize_no
    cmpq $1544, %rcx
    ja .Lv6_initialize_no
    cmpq $2, %rsi
    je .Lv6_initialize_provider
    cmpq $4, %rsi
    jb .Lv6_initialize_no
    cmpq $10, %rsi
    jbe .Lv6_initialize_provider
    cmpq $15, %rsi
    jne .Lv6_initialize_no
.Lv6_initialize_provider:
    movq %r12, %rdi
    leaq (V6_INITIALIZER + 256)(%rbx), %rdx
    leaq V6_RESPONSE(%rbx), %r8
    movl $RESPONSE, %r9d
    call trnm_task_provider
    cmpq $24, %rax
    jb .Lv6_initialize_no
    cmpq $124, %rax
    ja .Lv6_initialize_no
    movq %rax, %r14
.ifdef TRNM_GENERATION_OWNER_OBSERVER
    movl $6, %edi
    movq 0(%rsp), %rsi
    movq 8(%rsp), %rdx
    movq %rax, %rcx
    leaq V6_RESPONSE(%rbx), %r8
    call trnm_generation_owner_v3_observe
.endif
    leaq V6_RESPONSE(%rbx), %r13
    addq $1, %r15
    jmp .Lv6_initialize_loop
.Lv6_initialize_terminal:
    movq %rax, (V6_INITIALIZER + 248)(%rbx)
    movl $1, %eax
    jmp .Lv6_initialize_done
.Lv6_initialize_no:
    xorl %eax, %eax
.Lv6_initialize_done:
    LEAVE 32
.size .Lv6_initialize, .-.Lv6_initialize

/* run(buffers, provider, length), initialize -> owner -> final stage. */
.type .Lv6_run,@function
.Lv6_run:
    ENTER 16
    movq %rdi, %rbx
    movq %rsi, %r12
    leaq V6_SOURCE(%rbx), %r13
    movq %rdx, %r14
    xorl %r15d, %r15d
.Lv6_run_loop:
    cmpq $3, %r15
    jae .Lv6_run_refusal
    movq %r13, %rdi
    movq %r14, %rsi
    leaq V6_STAGE(%rbx), %rdx
    movl $OWNER, %ecx
    leaq V6_STAGE_WORK(%rbx), %r8
    movl $WORK, %r9d
    call trnm_generation_owner_v6_stage
    movq %rax, %rdx
    shrq $32, %rdx
    jnz .Lv6_run_refusal
    cmpl $PENDING, %eax
    je .Lv6_run_pending
    testl %eax, %eax
    jnz .Lv6_run_terminal_error
    cmpq $3, (V6_STAGE + 0)(%rbx)
    jne .Lv6_run_refusal
    cmpq $PUBLISHED, (V6_STAGE + 24)(%rbx)
    jne .Lv6_run_refusal
    jmp .Lv6_run_done
.Lv6_run_terminal_error:
    cmpq $0, (V6_STAGE + 24)(%rbx)
    jne .Lv6_run_refusal
    jmp .Lv6_run_done
.Lv6_run_pending:
    cmpq $0, (V6_STAGE + 24)(%rbx)
    jne .Lv6_run_refusal
    movq (V6_STAGE + 16)(%rbx), %r14
    testq %r14, %r14
    jz .Lv6_run_refusal
    cmpq $INPUT, %r14
    ja .Lv6_run_refusal
    movq (V6_STAGE + 8)(%rbx), %rax
    cmpq $6, %rax
    jne .Lv6_run_owner_action
    cmpq $1, (V6_STAGE + 0)(%rbx)
    jne .Lv6_run_refusal
    movq %rbx, %rdi
    movq %r12, %rsi
    movq %r14, %rdx
    call .Lv6_initialize
    testl %eax, %eax
    jz .Lv6_run_refusal
    leaq V6_INITIALIZER(%rbx), %r13
    movl $INITIAL, %r14d
    jmp .Lv6_run_next
.Lv6_run_owner_action:
    cmpq $7, %rax
    jne .Lv6_run_refusal
    cmpq $2, (V6_STAGE + 0)(%rbx)
    jne .Lv6_run_refusal
    leaq V6_INPUT(%rbx), %rdi
    leaq (V6_STAGE + 32768)(%rbx), %rsi
    movq %r14, %rdx
    call memcpy@PLT
    movq %rbx, %rdi
    movq %r12, %rsi
    movq %r14, %rdx
    call .Lv6_run_owner
    movq %rax, (V6_OWNER + 248)(%rbx)
    leaq V6_OWNER(%rbx), %r13
    movl $OWNER, %r14d
.Lv6_run_next:
    addq $1, %r15
    jmp .Lv6_run_loop
.Lv6_run_refusal:
    movq %rbx, %rdi
    call .Lv6_stage_refusal
.Lv6_run_done:
    LEAVE 16
.size .Lv6_run, .-.Lv6_run

.globl trnm_generation_sqlite_owner_v6
.type trnm_generation_sqlite_owner_v6,@function
trnm_generation_sqlite_owner_v6:
    ENTER 16
    /* Validate in the exact v5 order, including overflow-safe disjointness. */
    testq %rdi, %rdi
    jz .Lv6_entry_input
    testq %rsi, %rsi
    jz .Lv6_entry_input
    cmpq $SOURCE, %rsi
    ja .Lv6_entry_input
    testq %rdx, %rdx
    jz .Lv6_entry_output
    cmpq $PUBLISHED, %rcx
    jb .Lv6_entry_output
    movq %rdi, %rax
    addq %rsi, %rax
    jc .Lv6_entry_input
    movq %rdx, %r8
    addq $PUBLISHED, %r8
    jc .Lv6_entry_input
    cmpq %rdx, %rax
    jbe .Lv6_entry_allocate
    cmpq %rdi, %r8
    ja .Lv6_entry_input
.Lv6_entry_allocate:
    movq %rdi, %r12
    movq %rsi, %r13
    movq %rdx, %r14
    movl $1, %edi
    movl $V6_BYTES, %esi
    call calloc@PLT
    testq %rax, %rax
    jz .Lv6_entry_allocation
    movq %rax, %rbx
    leaq V6_SOURCE(%rbx), %rdi
    movq %r12, %rsi
    movq %r13, %rdx
    call memcpy@PLT
    movq $104, 0(%rsp)
    call trnm_task_provider_new
    testq %rax, %rax
    jz .Lv6_entry_erase
    movq %rax, %r15
    movq %rbx, %rdi
    movq %r15, %rsi
    movq %r13, %rdx
    call .Lv6_run
    movq %rax, 0(%rsp)
    movq %r15, %rdi
    call trnm_task_provider_reset
    cmpq $0, 0(%rsp)
    jne .Lv6_entry_provider_free
    testq %rax, %rax
    jz .Lv6_entry_provider_free
    movq $106, 0(%rsp)
.Lv6_entry_provider_free:
    movq %r15, %rdi
    call trnm_task_provider_free
    cmpq $0, 0(%rsp)
    jne .Lv6_entry_erase
    movq %r14, %rdi
    leaq (V6_STAGE + 60000)(%rbx), %rsi
    movl $PUBLISHED, %edx
    call memcpy@PLT
.Lv6_entry_erase:
    /* Observable zeroing precedes free, including allocation/provider failure. */
    movq %rbx, %rdi
    movl $V6_BYTES, %ecx
    xorl %eax, %eax
    cld
    rep stosb
    movq %rbx, %rdi
    call free@PLT
    movq 0(%rsp), %rax
    jmp .Lv6_entry_done
.Lv6_entry_input:
    movl $100, %eax
    jmp .Lv6_entry_done
.Lv6_entry_output:
    movl $102, %eax
    jmp .Lv6_entry_done
.Lv6_entry_allocation:
    movl $104, %eax
.Lv6_entry_done:
    LEAVE 16
.size trnm_generation_sqlite_owner_v6, .-trnm_generation_sqlite_owner_v6

.section .note.GNU-stack,"",@progbits
