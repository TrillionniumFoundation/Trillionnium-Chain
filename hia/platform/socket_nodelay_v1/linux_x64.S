/* Standalone borrowed TCP_NODELAY syscall transport, Linux x86-64 LP64. */
.text
.globl nd_setsockopt_raw
.type nd_setsockopt_raw,@function
nd_setsockopt_raw:
    cmpq $54,%rsi
    jne .Lrefuse
    cmpq $6,%rdx
    jne .Lrefuse
    cmpq $1,%rcx
    jne .Lrefuse
    cmpl $1,%r8d
    ja .Lrefuse
    cmpq $4,%r9
    jne .Lrefuse
    movq %rsi,%rax
    movq %rdx,%rsi
    movq %rcx,%rdx
    movl %r8d,-4(%rsp)
    leaq -4(%rsp),%r10
    movq %r9,%r8
    syscall
    ret
.Lrefuse:
    ud2
.size nd_setsockopt_raw,.-nd_setsockopt_raw
.section .note.GNU-stack,"",@progbits
