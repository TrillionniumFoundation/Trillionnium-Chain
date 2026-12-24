/* Fixed Linux x86-64 process transport. All arithmetic is actual HIA f0. */
.global _start
.extern f0
.section .text
_start:
    pushfq
    push %rax
    push %rcx
    push %rdx
    push %rsi
    push %rdi
    push %r11
ready_write:
    mov $1,%eax
    mov $2,%edi
    lea ready_marker(%rip),%rsi
    mov $1,%edx
    syscall
    cmp $-4,%rax
    je ready_write
    cmp $1,%rax
    jne transport_fail
    pop %r11
    pop %rdi
    pop %rsi
    pop %rdx
    pop %rcx
    pop %rax
    popfq
    xor %ebx,%ebx
read_frame:
    xor %eax,%eax
    xor %edi,%edi
    lea frame(%rip),%rsi
    add %rbx,%rsi
    mov $336,%edx
    sub %rbx,%rdx
    syscall
    cmp $-4,%rax
    je read_frame
    test %rax,%rax
    jle transport_fail
    add %rax,%rbx
    cmp $336,%rbx
    jb read_frame
read_eof:
    xor %eax,%eax
    xor %edi,%edi
    lea extra(%rip),%rsi
    mov $1,%edx
    syscall
    cmp $-4,%rax
    je read_eof
    test %rax,%rax
    jne transport_fail
    /* SysV borrowed buffer pairs: pointer, u64 length. */
    lea frame(%rip),%rdi
    mov $336,%esi
    lea output(%rip),%rdx
    mov $24,%ecx
    lea scratch(%rip),%r8
    mov $8,%r9d
    call f0
    mov %eax,%eax
    mov %rax,result(%rip)
    xor %ebx,%ebx
write_result:
    mov $1,%eax
    mov $1,%edi
    lea result(%rip),%rsi
    add %rbx,%rsi
    mov $376,%edx
    sub %rbx,%rdx
    syscall
    cmp $-4,%rax
    je write_result
    test %rax,%rax
    jle transport_fail
    add %rax,%rbx
    cmp $376,%rbx
    jb write_result
    xor %edi,%edi
    mov $60,%eax
    syscall
transport_fail:
    mov $1,%edi
    mov $60,%eax
    syscall
.section .data
ready_marker: .byte 0x52
.balign 16
result:
    .quad 0
output:
    .fill 24,1,0xa5
scratch:
    .byte 0x19,0x7e,0x00,0xff,0x31,0x55,0xa6,0xcc
frame:
    .zero 336
extra:
    .byte 0
.section .note.GNU-stack,"",@progbits
