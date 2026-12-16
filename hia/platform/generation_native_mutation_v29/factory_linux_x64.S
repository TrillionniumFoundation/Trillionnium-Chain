/* V29 fixed-native physical factory. No caller-selected physical function
 * enters the composition. Frozen business/cleanup instructions remain intact;
 * the private bridge only translates old48 to typed56 descriptor layout.
 * Borrowed stack pointers are cleared; caller socket ownership is retained.
 */
.text
.hidden gm29_mutation_new_private
.hidden gm29_witness_new_private
.hidden trnm_witness_owned_transport_v25_new
.hidden trnm_witness_linux_io_v26_new
.hidden trnm_witness_linux_io_v26_local
.hidden trnm_witness_linux_io_v26_transport
.hidden trnm_witness_linux_io_v26_release

.globl trnm_generation_native_mutation_v29_new
.type trnm_generation_native_mutation_v29_new,@function
trnm_generation_native_mutation_v29_new:
    cld
    pushq %rbp
    pushq %rbx
    pushq %r12
    pushq %r13
    pushq %r14
    pushq %r15
    subq $136,%rsp
    movq %rdi,0(%rsp)
    movq %rsi,8(%rsp)
    movq %rdx,16(%rsp)
    movq %rcx,24(%rsp)
    movq %r8,32(%rsp)
    testq %r9,%r9
    jz .Lfactory29_retained
    movq %r9,%rax
    addq $32,%rax
    jc .Lfactory29_retained
    cmpq $0,0(%r9)
    je .Lfactory29_retained
    cmpl $0,12(%r9)
    jne .Lfactory29_retained
    movq 0(%r9),%rax
    movq %rax,48(%rsp)
    movq 16(%r9),%rax
    movq %rax,64(%rsp)
    movq 24(%r9),%rax
    movq %rax,72(%rsp)
    movslq 8(%r9),%rdi
    call trnm_witness_linux_io_v26_new@PLT
    testq %rax,%rax
    jnz .Lfactory29_provider_refused
    movq %rdx,%rbx
    movq 48(%rsp),%rax
    movq %rax,80(%rsp)
    leaq gm29_linux_local(%rip),%rax
    movq %rax,88(%rsp)
    movq %rbx,96(%rsp)
    leaq gm29_linux_release(%rip),%rax
    movq %rax,104(%rsp)
    movq 64(%rsp),%rax
    movq %rax,112(%rsp)
    movq 72(%rsp),%rax
    movq %rax,120(%rsp)
    movq 0(%rsp),%rdi
    movq 8(%rsp),%rsi
    movq 16(%rsp),%rdx
    movq 24(%rsp),%rcx
    movq 32(%rsp),%r8
    leaq 80(%rsp),%r9
    call gm29_mutation_new_private@PLT
    cmpq $199,%rax
    jne .Lfactory29_return
    /* Retained199 has not called or adopted this idle physical owner. */
    movq %rbx,%rdi
    call trnm_witness_linux_io_v26_release@PLT
.Lfactory29_retained:
    movl $199,%eax
    xorl %edx,%edx
    jmp .Lfactory29_return
.Lfactory29_provider_refused:
    movabsq $0x100000000,%rcx
    orq %rcx,%rax
    xorl %edx,%edx
.Lfactory29_return:
    movq %rax,%r13
    movq %rdx,%r14
    cld
    movq %rsp,%rdi
    movl $136,%ecx
    xorl %eax,%eax
    rep stosb
    movq %r13,%rax
    movq %r14,%rdx
    addq $136,%rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    popq %rbp
    ret
.size trnm_generation_native_mutation_v29_new,.-trnm_generation_native_mutation_v29_new

/* Called only by the retained V20 constructor with its captured descriptor.
 * Signer/local/context/release/audit are unchanged; transport is fixed native.
 */
.globl gm29_witness_new_private
.type gm29_witness_new_private,@function
gm29_witness_new_private:
    cld
    subq $72,%rsp
    movq 0(%r9),%rax
    movq %rax,0(%rsp)
    movq 8(%r9),%rax
    movq %rax,8(%rsp)
    leaq gm29_linux_transport(%rip),%rax
    movq %rax,16(%rsp)
    movq 16(%r9),%rax
    movq %rax,24(%rsp)
    movq 24(%r9),%rax
    movq %rax,32(%rsp)
    movq 32(%r9),%rax
    movq %rax,40(%rsp)
    movq 40(%r9),%rax
    movq %rax,48(%rsp)
    movq %rsp,%r9
    call trnm_witness_owned_transport_v25_new@PLT
    movq %rax,%r10
    movq %rdx,%r11
    cld
    movq %rsp,%rdi
    movl $72,%ecx
    xorl %eax,%eax
    rep stosb
    movq %r10,%rax
    movq %r11,%rdx
    addq $72,%rsp
    ret
.size gm29_witness_new_private,.-gm29_witness_new_private

/* Local LEA addresses resolve inside this object. The complete linked-text
 * reader checks all three exact direct native JMP targets in the same image. */
.type gm29_linux_local,@function
gm29_linux_local:
    jmp trnm_witness_linux_io_v26_local@PLT
.size gm29_linux_local,.-gm29_linux_local
.type gm29_linux_transport,@function
gm29_linux_transport:
    jmp trnm_witness_linux_io_v26_transport@PLT
.size gm29_linux_transport,.-gm29_linux_transport
.type gm29_linux_release,@function
gm29_linux_release:
    jmp trnm_witness_linux_io_v26_release@PLT
.size gm29_linux_release,.-gm29_linux_release
.section .note.GNU-stack,"",@progbits
