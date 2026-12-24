/* Minimal synchronous borrowed ioctl transport, Linux x86-64. */
.text
.globl nb_ioctl_raw
.type nb_ioctl_raw,@function
nb_ioctl_raw:
    movq %rsi,%rax
    movq %rdx,%rsi
    movl %ecx,-4(%rsp)
    leaq -4(%rsp),%rdx
    syscall
    ret
.size nb_ioctl_raw,.-nb_ioctl_raw
.section .note.GNU-stack,"",@progbits
