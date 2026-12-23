/* Linux x86-64 SysV transport only. All I/O decisions come from the HIA step.
 * The shared description offset is never inspected or restored here.
 */
.text
.hidden trnm_node_init_io_step_hia_v1

.globl trnm_node_init_write_sync_hia_v1
.type trnm_node_init_write_sync_hia_v1,@function
trnm_node_init_write_sync_hia_v1:
    xorl %ecx, %ecx
    xorl %r8d, %r8d
    jmp .Ltransport
.size trnm_node_init_write_sync_hia_v1,.-trnm_node_init_write_sync_hia_v1

.globl trnm_node_init_read_prefix_hia_v1
.type trnm_node_init_read_prefix_hia_v1,@function
trnm_node_init_read_prefix_hia_v1:
    movl $1, %r8d
    jmp .Ltransport
.size trnm_node_init_read_prefix_hia_v1,.-trnm_node_init_read_prefix_hia_v1

.globl trnm_node_init_sync_hia_v1
.type trnm_node_init_sync_hia_v1,@function
trnm_node_init_sync_hia_v1:
    xorl %esi, %esi
    xorl %edx, %edx
    xorl %ecx, %ecx
    movl $2, %r8d
    jmp .Ltransport
.size trnm_node_init_sync_hia_v1,.-trnm_node_init_sync_hia_v1

.type trnm_node_init_io_transport_v1,@function
trnm_node_init_io_transport_v1:
.Ltransport:
    pushq %rbx
    pushq %r12
    pushq %r13
    pushq %r14
    pushq %r15
    subq $96, %rsp
    movslq %edi, %rbx
    movq %rsi, %r12
    movq %rcx, %r13
    movq $0, 0(%rsp)
    movl $0x3153494e, 0(%rsp)
    movb %r8b, 4(%rsp)
    movq %rdx, 8(%rsp)
    movq $0, 16(%rsp)
    movq $0, 24(%rsp)

.Lstep:
    leaq 0(%rsp), %rdi
    movl $32, %esi
    leaq 32(%rsp), %rdx
    movl $48, %ecx
    leaq 80(%rsp), %r8
    xorl %r9d, %r9d
    call trnm_node_init_io_step_hia_v1
    testq %rax, %rax
    jnz .Lcontract_failure
    movq 32(%rsp), %r14
    cmpq $3, %r14
    je .Ldone
    cmpq $1, %r14
    je .Lsyscall
    cmpq $2, %r14
    jne .Lcontract_failure

.Lsyscall:
    movb %r14b, 5(%rsp)
    movq 48(%rsp), %r15
    movq %r15, 16(%rsp)
    movq 56(%rsp), %rax
    movq %rbx, %rdi
    movq 64(%rsp), %rsi
    addq %r12, %rsi
    movq 72(%rsp), %rdx
    syscall
    movq %rax, 24(%rsp)
    jmp .Lstep

.Ldone:
    movq 40(%rsp), %rax
    testq %rax, %rax
    jnz .Lreturn
    testq %r13, %r13
    jz .Lreturn
    movq 48(%rsp), %r14
    movq %r14, (%r13)
    jmp .Lreturn

.Lcontract_failure:
    movabsq $0x100000001, %rax
.Lreturn:
    addq $96, %rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    ret
.size trnm_node_init_io_transport_v1,.-trnm_node_init_io_transport_v1
.section .note.GNU-stack,"",@progbits
