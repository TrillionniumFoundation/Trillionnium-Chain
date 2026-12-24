/* Borrowed getpeername transport: exactly one Linux x86-64 syscall. */
.text
.globl pa_getpeername_raw
.type pa_getpeername_raw,@function
pa_getpeername_raw:
    cmpq $52,%rsi
    jne .Lrefuse
    movq %rsi,%rax
    movq %rdx,%rsi
    movq %rcx,%rdx
    syscall
    ret
.Lrefuse:
    ud2
.size pa_getpeername_raw,.-pa_getpeername_raw
.section .note.GNU-stack,"",@progbits
