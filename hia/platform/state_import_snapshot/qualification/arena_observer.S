/* Qualification only; never part of the production library.
 * Forward the original six arguments, actual return bits and actual errno.
 * The void callback receives argument values, not a writable saved frame.
 * It may observe memory and reserve a real MAP_FIXED_NOREPLACE guard page.
 * It never provides a row/SQL reply, a replacement pointer or a return code.
 */
.text
.p2align 4
.macro NOTIFY event,phase
    movq -40(%rbp),%rax
    movq %rax,0(%rsp)
    movq -48(%rbp),%rax
    movq %rax,8(%rsp)
    movq -88(%rbp),%rax
    movq %rax,16(%rsp)
    movq -80(%rbp),%rax
    movq %rax,24(%rsp)
    movq $\event,%rdi
    movq $\phase,%rsi
    movq -8(%rbp),%rdx
    movq -16(%rbp),%rcx
    movq -24(%rbp),%r8
    movq -32(%rbp),%r9
    call *-64(%rbp)
.endm

.macro WRAP name,event
.globl __wrap_\name
.hidden __wrap_\name
.type __wrap_\name,@function
__wrap_\name:
    cmpq $0,.Lobserver(%rip)
    jne .Lactive_\@
    jmp __real_\name@PLT
.Lactive_\@:
    pushq %rbp
    movq %rsp,%rbp
    subq $160,%rsp
    movq %rdi,-8(%rbp)
    movq %rsi,-16(%rbp)
    movq %rdx,-24(%rbp)
    movq %rcx,-32(%rbp)
    movq %r8,-40(%rbp)
    movq %r9,-48(%rbp)
    movq %rax,-56(%rbp)
    movq .Lobserver(%rip),%rax
    movq %rax,-64(%rbp)
    call __errno_location@PLT
    movq %rax,-72(%rbp)
    movl (%rax),%eax
    movq %rax,-80(%rbp)
    movq $0,-88(%rbp)
    NOTIFY \event,0
    movq -72(%rbp),%r10
    movq -80(%rbp),%rax
    movl %eax,(%r10)
    movq -8(%rbp),%rdi
    movq -16(%rbp),%rsi
    movq -24(%rbp),%rdx
    movq -32(%rbp),%rcx
    movq -40(%rbp),%r8
    movq -48(%rbp),%r9
    movq -56(%rbp),%rax
    call __real_\name@PLT
    movq %rax,-88(%rbp)
    movq -72(%rbp),%r10
    movl (%r10),%eax
    movq %rax,-80(%rbp)
    NOTIFY \event,1
    movq -72(%rbp),%r10
    movq -80(%rbp),%rax
    movl %eax,(%r10)
    movq -88(%rbp),%rax
    leave
    ret
.size __wrap_\name,.-__wrap_\name
.endm

WRAP trnm_snapshot_coordinator_step,1
WRAP trnm_task_provider,2
WRAP trnm_snapshot_rows_step,3
WRAP mremap,4
WRAP malloc,5
WRAP trnm_task_provider_reset,6

.p2align 4
.globl trnm_snapshot_arena_observer_set
.type trnm_snapshot_arena_observer_set,@function
trnm_snapshot_arena_observer_set:
    movq %rdi,.Lobserver(%rip)
    ret
.size trnm_snapshot_arena_observer_set,.-trnm_snapshot_arena_observer_set

.bss
.p2align 3
.Lobserver:
    .zero 8
.section .note.GNU-stack,"",@progbits
