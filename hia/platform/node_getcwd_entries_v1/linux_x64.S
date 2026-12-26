/* Private generic-cwd iterator: dot entries are returned to outer HIA. */
/* Linux x86-64 transport for HIA-owned directory enumeration.
 * The public output is six u64 words: fd, capacity, cursor, valid, name offset,
 * name length. Only a successful open or name publishes these words.
 * Stack slot 304 tracks only a descriptor opened by this invocation. Refusal
 * cleanup never closes a descriptor supplied by the iterator caller.
 */
.text
.hidden trnm_node_getcwd_entries_step_hia_v1
.globl trnm_node_getcwd_entries_hia_v1
.type trnm_node_getcwd_entries_hia_v1,@function
trnm_node_getcwd_entries_hia_v1:
    pushq %rbx
    pushq %r12
    pushq %r13
    pushq %r14
    pushq %r15
    subq $352, %rsp
    movq %rdi, %r14
    movq %rsi, %r15
    movq %rdx, %r12
    movq %rdi, 288(%rsp)
    movq %rsi, 296(%rsp)
    movq $-1, 304(%rsp)
    testq %r14, %r14
    jz .Lndn_contract
    testq %r12, %r12
    jz .Lndn_contract
    cmpq $64, %r15
    jb .Lndn_contract
    movl 4(%r14), %r13d
    movq %r13, 312(%rsp)
    movq 8(%r14), %rax
    movq %rax, 320(%rsp)
    movq 16(%r14), %rax
    movq %rax, 328(%rsp)
    testl %r13d, %r13d
    jz .Lndn_step
    cmpl $3, %r13d
    je .Lndn_step
    cmpl $5, %r13d
    jne .Lndn_contract
.Lndn_step:
    leaq 208(%rsp), %rdi
    movl $10, %ecx
    movq $-1, %rax
    rep stosq
    movq %r14, %rdi
    movq %r15, %rsi
    leaq 208(%rsp), %rdx
    movl $80, %ecx
    leaq 288(%rsp), %r8
    xorl %r9d, %r9d
    call trnm_node_getcwd_entries_step_hia_v1
    testl %eax, %eax
    jnz .Lndn_contract
    movq 208(%rsp), %rax
    testq %rax, %rax
    jz .Lndn_done
    cmpq $1, %rax
    je .Lndn_open
    cmpq $2, %rax
    je .Lndn_stat
    cmpq $3, %rax
    je .Lndn_read
    cmpq $4, %rax
    je .Lndn_close
    jmp .Lndn_contract
.Lndn_open:
    testl %r13d, %r13d
    jnz .Lndn_contract
    cmpl $0, 4(%r14)
    jne .Lndn_contract
    cmpq $257, 216(%rsp)
    jne .Lndn_contract
    cmpq $0, 224(%rsp)
    jne .Lndn_contract
    cmpq $1, 232(%rsp)
    jne .Lndn_contract
    cmpq $-1, 240(%rsp)
    jne .Lndn_contract
    cmpq $0, 248(%rsp)
    jne .Lndn_contract
    cmpq $0, 256(%rsp)
    jne .Lndn_contract
    cmpq $0, 264(%rsp)
    jne .Lndn_contract
    cmpq $591872, 272(%rsp)
    jne .Lndn_contract
    cmpq $-100, 280(%rsp)
    jne .Lndn_contract
    movl $257, %eax
    movq $-100, %rdi
    leaq 64(%r14), %rsi
    movl $591872, %edx
    xorl %r10d, %r10d
    syscall
    movq %rax, 336(%rsp)
    cmpq $2147483647, %rax
    ja .Lndn_open_frame
    movq %rax, 304(%rsp)
.Lndn_open_frame:
    movq %r14, %rsi
    movq %rsp, %rdi
    movl $8, %ecx
    rep movsq
    movl $1, 4(%rsp)
    movq 336(%rsp), %rax
    movq %rax, 40(%rsp)
    movq %rsp, %r14
    movl $64, %r15d
    jmp .Lndn_step
.Lndn_stat:
    testl %r13d, %r13d
    jnz .Lndn_contract
    cmpl $1, 4(%r14)
    jne .Lndn_contract
    cmpq $5, 216(%rsp)
    jne .Lndn_contract
    cmpq $0, 224(%rsp)
    jne .Lndn_contract
    cmpq $2, 232(%rsp)
    jne .Lndn_contract
    movq 240(%rsp), %rbx
    cmpq $2147483647, %rbx
    ja .Lndn_contract
    cmpq 304(%rsp), %rbx
    jne .Lndn_contract
    cmpq 40(%r14), %rbx
    jne .Lndn_contract
    cmpq $0, 248(%rsp)
    jne .Lndn_contract
    cmpq $0, 256(%rsp)
    jne .Lndn_contract
    cmpq $0, 264(%rsp)
    jne .Lndn_contract
    cmpq $0, 272(%rsp)
    jne .Lndn_contract
    cmpq $0, 280(%rsp)
    jne .Lndn_contract
    leaq 64(%rsp), %rdi
    movl $18, %ecx
    xorl %eax, %eax
    rep stosq
    movq %rbx, 8(%rsp)
    movl $2, 4(%rsp)
    movl $5, %eax
    movq %rbx, %rdi
    leaq 64(%rsp), %rsi
    syscall
    movq %rax, 40(%rsp)
    movq %rsp, %r14
    movl $208, %r15d
    jmp .Lndn_step
.Lndn_read:
    cmpl $3, %r13d
    jne .Lndn_contract
    movl 4(%r14), %eax
    cmpl $3, %eax
    je .Lndn_read_fields
    cmpl $4, %eax
    jne .Lndn_contract
.Lndn_read_fields:
    cmpq $217, 216(%rsp)
    jne .Lndn_contract
    cmpq $0, 224(%rsp)
    jne .Lndn_contract
    cmpq $4, 232(%rsp)
    jne .Lndn_contract
    movq 240(%rsp), %rbx
    cmpq $2147483647, %rbx
    ja .Lndn_contract
    cmpq 320(%rsp), %rbx
    jne .Lndn_contract
    cmpq 8(%r14), %rbx
    jne .Lndn_contract
    movq 248(%rsp), %rax
    cmpq 328(%rsp), %rax
    jne .Lndn_contract
    cmpq 16(%r14), %rax
    jne .Lndn_contract
    cmpq $32768, %rax
    jb .Lndn_contract
    cmpq $1048576, %rax
    ja .Lndn_contract
    movq 256(%rsp), %rdx
    cmpq 264(%rsp), %rdx
    jne .Lndn_contract
    cmpq %rax, %rdx
    ja .Lndn_contract
    cmpq $0, 272(%rsp)
    jne .Lndn_contract
    cmpq $0, 280(%rsp)
    jne .Lndn_contract
    cmpl $3, 4(%r14)
    jne .Lndn_read_previous_raw
    cmpq 32(%r14), %rdx
    jne .Lndn_contract
    jmp .Lndn_read_effect
.Lndn_read_previous_raw:
    cmpq 40(%r14), %rdx
    jne .Lndn_contract
    testq %rdx, %rdx
    jz .Lndn_contract
.Lndn_read_effect:
    movq %rdx, 24(%r14)
    movq %rdx, 32(%r14)
    movl $4, 4(%r14)
    movl $217, %eax
    movq %rbx, %rdi
    leaq 64(%r14), %rsi
    movq 248(%rsp), %rdx
    syscall
    movq %rax, 40(%r14)
    jmp .Lndn_step
.Lndn_close:
    cmpq $3, 216(%rsp)
    jne .Lndn_contract
    movq 240(%rsp), %rbx
    cmpq $2147483647, %rbx
    ja .Lndn_contract
    cmpq 8(%r14), %rbx
    jne .Lndn_contract
    cmpq $0, 248(%rsp)
    jne .Lndn_contract
    cmpq $0, 256(%rsp)
    jne .Lndn_contract
    cmpq $0, 264(%rsp)
    jne .Lndn_contract
    cmpq $0, 272(%rsp)
    jne .Lndn_contract
    cmpq $0, 280(%rsp)
    jne .Lndn_contract
    testl %r13d, %r13d
    jz .Lndn_cleanup_close
    cmpl $5, %r13d
    jne .Lndn_contract
    cmpl $5, 4(%r14)
    jne .Lndn_contract
    cmpq $6, 232(%rsp)
    jne .Lndn_contract
    cmpq $0, 224(%rsp)
    jne .Lndn_contract
    cmpq 320(%rsp), %rbx
    jne .Lndn_contract
    movq %r14, %rsi
    movq %rsp, %rdi
    movl $8, %ecx
    rep movsq
    movl $6, 4(%rsp)
    jmp .Lndn_close_effect
.Lndn_cleanup_close:
    cmpl $2, 4(%r14)
    jne .Lndn_contract
    cmpq $7, 232(%rsp)
    jne .Lndn_contract
    cmpq 304(%rsp), %rbx
    jne .Lndn_contract
    movq 224(%rsp), %rax
    cmpq $1, %rax
    jb .Lndn_contract
    cmpq $4095, %rax
    ja .Lndn_contract
    movq %rax, 48(%rsp)
    movq $-1, 304(%rsp)
    movl $7, 4(%rsp)
.Lndn_close_effect:
    movl $3, %eax
    movq %rbx, %rdi
    syscall
    movq %rax, 40(%rsp)
    movq %rsp, %r14
    movl $64, %r15d
    jmp .Lndn_step
.Lndn_done:
    cmpq $0, 216(%rsp)
    jne .Lndn_contract
    cmpq $0, 232(%rsp)
    jne .Lndn_contract
    movq 224(%rsp), %rax
    testq %rax, %rax
    jnz .Lndn_done_error
    testl %r13d, %r13d
    jz .Lndn_done_open
    cmpl $3, %r13d
    je .Lndn_done_name
    cmpl $5, %r13d
    jne .Lndn_contract
    cmpl $6, 4(%r14)
    jne .Lndn_contract
    jmp .Lndn_done_empty_fields
.Lndn_done_open:
    cmpl $2, 4(%r14)
    jne .Lndn_contract
    movq 240(%rsp), %rax
    cmpq 304(%rsp), %rax
    jne .Lndn_contract
    cmpq $2147483647, %rax
    ja .Lndn_contract
    cmpq $32768, 248(%rsp)
    jb .Lndn_contract
    cmpq $1048576, 248(%rsp)
    ja .Lndn_contract
    cmpq $0, 256(%rsp)
    jne .Lndn_contract
    cmpq $0, 264(%rsp)
    jne .Lndn_contract
    cmpq $0, 272(%rsp)
    jne .Lndn_contract
    cmpq $0, 280(%rsp)
    jne .Lndn_contract
    movq $-1, 304(%rsp)
    jmp .Lndn_publish
.Lndn_done_name:
    movl 4(%r14), %eax
    cmpl $3, %eax
    je .Lndn_done_name_fields
    cmpl $4, %eax
    jne .Lndn_contract
.Lndn_done_name_fields:
    movq 240(%rsp), %rax
    cmpq 320(%rsp), %rax
    jne .Lndn_contract
    movq 248(%rsp), %rax
    cmpq 328(%rsp), %rax
    jne .Lndn_contract
    movq 264(%rsp), %rcx
    cmpq %rax, %rcx
    ja .Lndn_contract
    movq 256(%rsp), %rdx
    cmpq %rcx, %rdx
    ja .Lndn_contract
    cmpl $3, 4(%r14)
    jne .Lndn_done_name_raw
    cmpq 32(%r14), %rcx
    jne .Lndn_contract
    cmpq 24(%r14), %rdx
    jbe .Lndn_contract
    jmp .Lndn_done_name_range
.Lndn_done_name_raw:
    cmpq 40(%r14), %rcx
    jne .Lndn_contract
    testq %rcx, %rcx
    jz .Lndn_contract
.Lndn_done_name_range:
    movq 272(%rsp), %rax
    cmpq $19, %rax
    jb .Lndn_contract
    addq 280(%rsp), %rax
    jc .Lndn_contract
    cmpq %rdx, %rax
    jae .Lndn_contract
    cmpb $0, 64(%r14,%rax)
    jne .Lndn_contract
    movq %rdx, 24(%r14)
    movq %rcx, 32(%r14)
    movq $0, 40(%r14)
    movq $0, 48(%r14)
    movl $3, 4(%r14)
.Lndn_publish:
    leaq 240(%rsp), %rsi
    movq %r12, %rdi
    movl $6, %ecx
    rep movsq
    xorl %eax, %eax
    jmp .Lndn_return
.Lndn_done_error:
    testl %r13d, %r13d
    jz .Lndn_open_error
    cmpl $3, %r13d
    jne .Lndn_contract
    cmpl $4, 4(%r14)
    jne .Lndn_contract
    movabsq $0x100000003, %rdx
    cmpq %rdx, %rax
    je .Lndn_validate_eos
    movq 40(%r14), %rdx
    negq %rdx
    cmpq %rdx, %rax
    jne .Lndn_contract
    cmpq $2, %rax
    je .Lndn_contract
    jmp .Lndn_validate_errno
.Lndn_validate_eos:
    cmpq $0, 40(%r14)
    je .Lndn_done_empty_fields
    cmpq $-2, 40(%r14)
    jne .Lndn_contract
    jmp .Lndn_done_empty_fields
.Lndn_open_error:
    movl 4(%r14), %edx
    testl %edx, %edx
    jz .Lndn_open_path_error
    cmpl $1, %edx
    je .Lndn_open_syscall_error
    cmpl $7, %edx
    jne .Lndn_contract
    cmpq 48(%r14), %rax
    jne .Lndn_contract
    jmp .Lndn_validate_errno
.Lndn_open_syscall_error:
    movq 40(%r14), %rdx
    negq %rdx
    cmpq %rdx, %rax
    jne .Lndn_contract
    jmp .Lndn_validate_errno
.Lndn_open_path_error:
    cmpq $2, %rax
    je .Lndn_done_empty_fields
    movabsq $0x100000002, %rdx
    cmpq %rdx, %rax
    jne .Lndn_contract
    jmp .Lndn_done_empty_fields
.Lndn_validate_errno:
    cmpq $1, %rax
    jb .Lndn_contract
    cmpq $4095, %rax
    ja .Lndn_contract
.Lndn_done_empty_fields:
    cmpq $-1, 240(%rsp)
    jne .Lndn_contract
    cmpq $0, 248(%rsp)
    jne .Lndn_contract
    cmpq $0, 256(%rsp)
    jne .Lndn_contract
    cmpq $0, 264(%rsp)
    jne .Lndn_contract
    cmpq $0, 272(%rsp)
    jne .Lndn_contract
    cmpq $0, 280(%rsp)
    jne .Lndn_contract
    movq 224(%rsp), %rax
    jmp .Lndn_return
.Lndn_contract:
    movabsq $0x100000001, %rax
    movq 304(%rsp), %rdi
    cmpq $-1, %rdi
    je .Lndn_return
    movq %rax, 344(%rsp)
    movq $-1, 304(%rsp)
    movl $3, %eax
    syscall
    movq 344(%rsp), %rax
.Lndn_return:
    addq $352, %rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbx
    ret
.size trnm_node_getcwd_entries_hia_v1,.-trnm_node_getcwd_entries_hia_v1
.section .note.GNU-stack,"",@progbits
