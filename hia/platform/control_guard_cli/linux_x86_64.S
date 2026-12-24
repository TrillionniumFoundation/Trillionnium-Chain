/* Mechanical Linux x86-64 entry + allocator for the HIA f0 object.
 * No plan, guard, signature, or receipt policy is implemented here. */
.equ INPUT_CAP, 1048576
.equ OUTPUT_CAP, 1048576
.equ SCRATCH_BASE, 65536
.equ SCRATCH_MIN, 140800
.equ ALLOC_MAX, INPUT_CAP + 176

.section .text
.global _start
.type _start, @function
_start:
    cmpq $1,(%rsp)
    jne .Lusage
    lea input_buffer(%rip),%r14
    xor %r12d,%r12d
.Lread:
    xor %eax,%eax                     /* read(0, input + count, remaining) */
    xor %edi,%edi
    lea (%r14,%r12),%rsi
    mov $INPUT_CAP+1,%edx
    sub %r12d,%edx
    syscall
    cmp $-4,%rax                      /* EINTR */
    je .Lread
    test %rax,%rax
    js .Lio
    jz .Lcall
    add %rax,%r12
    cmp $INPUT_CAP,%r12
    ja .Lsize
    jmp .Lread
.Lcall:
    mov %r14,%rdi
    mov %r12,%rsi
    lea output_buffer(%rip),%r13
    mov %r13,%rdx
    mov $OUTPUT_CAP,%ecx
    lea scratch_buffer(%rip),%r8
    lea SCRATCH_BASE(%r12,%r12,2),%r9
    mov $SCRATCH_MIN,%eax
    cmp %rax,%r9
    cmovb %rax,%r9
    call f0
    cmpq $0,live_allocations(%rip)
    jne .Lcontract
    test %eax,%eax
    jnz .Lguard_exit
    mov (%r13),%r12                   /* first word: complete output size */
    cmp $16,%r12
    jb .Lcontract
    cmp $OUTPUT_CAP,%r12
    ja .Lcontract
.Lwrite:
    mov $1,%eax                       /* write(1, remaining output, count) */
    mov $1,%edi
    mov %r13,%rsi
    mov %r12,%rdx
    syscall
    cmp $-4,%rax
    je .Lwrite
    test %rax,%rax
    jle .Lio
    add %rax,%r13
    sub %rax,%r12
    jnz .Lwrite
    xor %edi,%edi
    jmp .Lexit
.Lguard_exit:
    cmp $10,%eax                      /* constructor result: 10..12 */
    jb .Lcontract
    cmp $12,%eax
    jbe .Lguard_status
    cmp $100,%eax                     /* wrapper result: 100..103 */
    jb .Lcontract
    cmp $103,%eax
    ja .Lcontract
.Lguard_status:
    mov %eax,%edi
    jmp .Lexit
.Lusage:
    mov $110,%edi
    jmp .Lexit
.Lsize:
    mov $111,%edi
    jmp .Lexit
.Lio:
    mov $112,%edi
    jmp .Lexit
.Lcontract:
    mov $113,%edi
.Lexit:
    mov $60,%eax
    syscall
    ud2
.size _start, .-_start

.global calloc
.hidden calloc
.type calloc, @function
calloc:
    cmpq $3,live_allocations(%rip)
    jae .Lalloc_fail
    mov %rdi,%rax
    mul %rsi
    test %rdx,%rdx
    jnz .Lalloc_fail
    cmp $ALLOC_MAX,%rax
    ja .Lalloc_fail
    lea 16(%rax),%rsi                 /* length + aligned private header */
    xor %edi,%edi
    mov $3,%edx                       /* PROT_READ | PROT_WRITE */
    mov $0x22,%r10d                   /* MAP_PRIVATE | MAP_ANONYMOUS */
    mov $-1,%r8
    xor %r9d,%r9d
    mov $9,%eax                       /* mmap */
    syscall
    cmp $-4095,%rax
    jae .Lalloc_fail
    mov %rsi,(%rax)
    incq live_allocations(%rip)
    add $16,%rax
    ret
.Lalloc_fail:
    xor %eax,%eax
    ret
.size calloc, .-calloc

.global free
.hidden free
.type free, @function
free:
    test %rdi,%rdi
    jz .Lfree_done
    cmpq $0,live_allocations(%rip)
    je .Lcontract
    sub $16,%rdi
    mov (%rdi),%rsi
    mov $11,%eax                      /* munmap */
    syscall
    test %rax,%rax
    jnz .Lcontract
    decq live_allocations(%rip)
.Lfree_done:
    ret
.size free, .-free

.section .bss
.balign 16
input_buffer:
    .zero INPUT_CAP+1
.balign 16
output_buffer:
    .zero OUTPUT_CAP
.balign 16
scratch_buffer:
    .zero SCRATCH_BASE+3*INPUT_CAP
live_allocations:
    .zero 8
.section .note.GNU-stack,"",@progbits
