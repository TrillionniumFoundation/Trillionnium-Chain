/* Trusted post-exec marker for the exact flat HIA ELF carrier v1.
 * Preserve all initial registers/flags/stack before original entry. */
.section .text
.global ready_entry_v1
ready_entry_v1:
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
    jne ready_failed
    pop %r11
    pop %rdi
    pop %rsi
    pop %rdx
    pop %rcx
    pop %rax
    popfq
    jmp *original_entry(%rip)
ready_failed:
    mov $60,%eax
    mov $1,%edi
    syscall
ready_marker:
    .byte 0x52
original_entry:
    .quad 0x4000b0
.section .note.GNU-stack,"",@progbits
