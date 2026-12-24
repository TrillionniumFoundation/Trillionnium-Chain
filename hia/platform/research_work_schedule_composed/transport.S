/* Bounded Linux x86-64 transport; no arithmetic or semantic decisions. */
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
    mov $(INPUT_LIMIT+1),%edx
    sub %rbx,%rdx
    syscall
    cmp $-4,%rax
    je read_frame
    test %rax,%rax
    js transport_fail
    jz call_core
    add %rax,%rbx
    cmp $INPUT_LIMIT,%rbx
    ja transport_fail
    jmp read_frame
call_core:
    mov %rbx,%r12
    lea frame(%rip),%rdi
    mov %r12,%rsi
    lea output(%rip),%rdx
    mov $OUTPUT_EXTENT,%ecx
    lea scratch(%rip),%r8
    mov $8,%r9d
    call f0
    mov %eax,%eax
    mov %rax,result(%rip)
    lea result(%rip),%rsi
    mov $(OUTPUT_EXTENT+16),%edx
    call write_all
    lea frame(%rip),%rsi
    mov %r12,%rdx
    call write_all
    xor %edi,%edi
    mov $60,%eax
    syscall
write_all:
    test %rdx,%rdx
    jz write_done
write_loop:
    mov $1,%eax
    mov $1,%edi
    syscall
    cmp $-4,%rax
    je write_loop
    test %rax,%rax
    jle transport_fail
    add %rax,%rsi
    sub %rax,%rdx
    jnz write_loop
write_done:
    ret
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
    .fill OUTPUT_EXTENT,1,0xa5
scratch:
    .byte 0x19,0x7e,0x00,0xff,0x31,0x55,0xa6,0xcc
.section .bss
.balign 16
frame:
    .zero INPUT_LIMIT+1
.section .note.GNU-stack,"",@progbits
