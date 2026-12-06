/* Qualification only. Never linked into the production snapshot library.
 * Preserve all six provider arguments and its actual uint64 return exactly.
 * The callback has no return value and cannot provide a provider result.
 */
.text
.p2align 4
.globl __wrap_trnm_task_provider
.hidden __wrap_trnm_task_provider
.type __wrap_trnm_task_provider,@function
__wrap_trnm_task_provider:
    pushq %rbp
    movq %rsp,%rbp
    subq $112,%rsp
    movq %rdi,-8(%rbp)
    movq %rsi,-16(%rbp)
    movq %rdx,-24(%rbp)
    movq %rcx,-32(%rbp)
    movq %r8,-40(%rbp)
    movq %r9,-48(%rbp)
    movq .Lobserver(%rip),%rax
    movq %rax,-64(%rbp)
    testq %rax,%rax
    je .Lactual_provider
    movq -48(%rbp),%rax
    movq %rax,(%rsp)
    xorl %edi,%edi
    movq -16(%rbp),%rsi
    movq -24(%rbp),%rdx
    movq -32(%rbp),%rcx
    xorl %r8d,%r8d
    xorl %r9d,%r9d
    call *-64(%rbp)
.Lactual_provider:
    movq -8(%rbp),%rdi
    movq -16(%rbp),%rsi
    movq -24(%rbp),%rdx
    movq -32(%rbp),%rcx
    movq -40(%rbp),%r8
    movq -48(%rbp),%r9
    call __real_trnm_task_provider@PLT
    movq %rax,-56(%rbp)
    cmpq $0,-64(%rbp)
    je .Lreturn_actual
    /* A required length or sentinel is not necessarily readable output. */
    xorl %r8d,%r8d
    cmpq $-2,%rax
    jae .Lafter_arguments
    cmpq -48(%rbp),%rax
    ja .Lafter_arguments
    movq -40(%rbp),%r8
.Lafter_arguments:
    movq -48(%rbp),%rax
    movq %rax,(%rsp)
    movl $1,%edi
    movq -16(%rbp),%rsi
    movq -24(%rbp),%rdx
    movq -32(%rbp),%rcx
    movq -56(%rbp),%r9
    call *-64(%rbp)
.Lreturn_actual:
    movq -56(%rbp),%rax
    leave
    ret
.size __wrap_trnm_task_provider,.-__wrap_trnm_task_provider

.p2align 4
.globl trnm_snapshot_wal_observer_set
.type trnm_snapshot_wal_observer_set,@function
trnm_snapshot_wal_observer_set:
    movq %rdi,.Lobserver(%rip)
    ret
.size trnm_snapshot_wal_observer_set,.-trnm_snapshot_wal_observer_set

.bss
.p2align 3
.Lobserver:
    .zero 8
.section .note.GNU-stack,"",@progbits
