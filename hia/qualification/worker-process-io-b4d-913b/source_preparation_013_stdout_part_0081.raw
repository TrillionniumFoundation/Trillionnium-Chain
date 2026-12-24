/* Linux x86-64 LP64 borrowed fixed socket timeval transport. */
.text
.globl st_setsockopt_raw
.type st_setsockopt_raw,@function
st_setsockopt_raw:
    cmpq $54,%rsi
    jne .Lrefuse
    cmpq $1,%rdx
    jne .Lrefuse
    cmpq $20,%rcx
    je .Loption
    cmpq $21,%rcx
    jne .Lrefuse
.Loption:
    testq %r8,%r8
    js .Lrefuse
    cmpq $999999,%r9
    ja .Lrefuse
    cmpq $16,8(%rsp)
    jne .Lrefuse
    movq %rsi,%rax
    movq %rdx,%rsi
    movq %rcx,%rdx
    movq %r8,-16(%rsp)
    movq %r9,-8(%rsp)
    leaq -16(%rsp),%r10
    movq $16,%r8
    syscall
    ret
.Lrefuse:
    ud2
.size st_setsockopt_raw,.-st_setsockopt_raw
.section .note.GNU-stack,"",@progbits
