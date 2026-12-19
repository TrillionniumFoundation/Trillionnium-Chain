.text
.equ MAGIC,0x315632325254574e
/* Independent x86-64 reference; only the HIA-emitted object is linked. */
.globl trnm_witness_linux_io_v26_new
.type trnm_witness_linux_io_v26_new,@function
trnm_witness_linux_io_v26_new:
 pushq %rbx
 pushq %r12
 pushq %r13
 subq $16,%rsp
 testq %rdi,%rdi
 js .Lnew_invalid
 cmpq $2147483647,%rdi
 ja .Lnew_invalid
 movl $72,%eax
 movl $1030,%esi
 xorl %edx,%edx
 syscall
 testq %rax,%rax
 js .Lnew_direct_error
 movq %rax,%rbx
 movl $4,4(%rsp)
 movl $55,%eax
 movq %rbx,%rdi
 movl $1,%esi
 movl $3,%edx
 movq %rsp,%r10
 leaq 4(%rsp),%r8
 syscall
 testq %rax,%rax
 js .Lnew_close_error
 cmpl $4,4(%rsp)
 jne .Lnew_wrong_socket
 cmpl $1,(%rsp)
 jne .Lnew_wrong_socket
 movl $4,4(%rsp)
 movl $55,%eax
 movq %rbx,%rdi
 movl $1,%esi
 movl $39,%edx
 movq %rsp,%r10
 leaq 4(%rsp),%r8
 syscall
 testq %rax,%rax
 js .Lnew_close_error
 cmpl $4,4(%rsp)
 jne .Lnew_wrong_socket
 cmpl $1,(%rsp)
 jne .Lnew_wrong_socket
 movl $9,%eax
 xorl %edi,%edi
 movl $4096,%esi
 movl $3,%edx
 movl $34,%r10d
 movq $-1,%r8
 xorl %r9d,%r9d
 syscall
 cmpq $-4095,%rax
 jae .Lnew_close_error
 movq %rax,%r12
 movabsq $MAGIC,%rax
 movq %rax,(%r12)
 movq %rbx,16(%r12)
 call .Lclock_absolute
 testq %rdx,%rdx
 jnz .Lnew_clock_error
 movq %rax,24(%r12)
 xorl %eax,%eax
 movq %r12,%rdx
 jmp .Lnew_return
.Lnew_clock_error:
 movq %rdx,%r13
 movl $3,%eax
 movq %rbx,%rdi
 syscall
 movl $11,%eax
 movq %r12,%rdi
 movl $4096,%esi
 syscall
 movq %r13,%rax
 xorl %edx,%edx
 jmp .Lnew_return
.Lnew_wrong_socket:
 movq $-95,%rax
.Lnew_close_error:
 negq %rax
 movq %rax,%r13
 movl $3,%eax
 movq %rbx,%rdi
 syscall
 movq %r13,%rax
 xorl %edx,%edx
 jmp .Lnew_return
.Lnew_direct_error:
 negq %rax
 xorl %edx,%edx
 jmp .Lnew_return
.Lnew_invalid:
 movl $22,%eax
 xorl %edx,%edx
.Lnew_return:
 addq $16,%rsp
 popq %r13
 popq %r12
 popq %rbx
 ret
.size trnm_witness_linux_io_v26_new,.-trnm_witness_linux_io_v26_new
/* RAX actual monotonic nanoseconds; RDX exact errno or zero. */
.Lclock_absolute:
 subq $24,%rsp
 movl $228,%eax
 movl $1,%edi
 movq %rsp,%rsi
 syscall
 testq %rax,%rax
 js .Lclock_sys_error
 movq (%rsp),%rax
 testq %rax,%rax
 js .Lclock_overflow
 movq 8(%rsp),%rsi
 cmpq $1000000000,%rsi
 jae .Lclock_overflow
 movl $1000000000,%ecx
 mulq %rcx
 testq %rdx,%rdx
 jnz .Lclock_overflow
 addq %rsi,%rax
 jc .Lclock_overflow
 xorl %edx,%edx
 addq $24,%rsp
 ret
.Lclock_sys_error:
 negq %rax
 movq %rax,%rdx
 xorl %eax,%eax
 addq $24,%rsp
 ret
.Lclock_overflow:
 movl $75,%edx
 xorl %eax,%eax
 addq $24,%rsp
 ret
.Lclock_relative:
 pushq %rdi
 call .Lclock_absolute
 popq %rcx
 testq %rdx,%rdx
 jnz .Lclock_relative_return
 subq 24(%rcx),%rax
 jnc .Lclock_relative_return
 movl $5,%edx
 xorl %eax,%eax
.Lclock_relative_return:
 ret

/* Private entropy staging preserves output on failure and erases every exit. */
.globl trnm_witness_linux_io_v26_local
.type trnm_witness_linux_io_v26_local,@function
trnm_witness_linux_io_v26_local:
 pushq %rbp
 pushq %rbx
 pushq %r12
 pushq %r13
 pushq %r14
 subq $48,%rsp
 movq %rdi,%r12
 movq %rsi,%rbx
 movq %r8,%r13
 movq %r9,%r14
 movq $0,40(%rsp)
 testq %r12,%r12
 jz .Llocal_fail
 movabsq $MAGIC,%rax
 cmpq %rax,(%r12)
 jne .Llocal_fail
 cmpq $0,8(%r12)
 jne .Llocal_fail
 testq %rcx,%rcx
 jnz .Llocal_fail
 testq %r13,%r13
 jz .Llocal_fail
 cmpq $1,%rbx
 je .Llocal_clock
 cmpq $2,%rbx
 jne .Llocal_fail
 cmpq $32,%r14
 jb .Llocal_fail
 movq $1,8(%r12)
 movq $1,40(%rsp)
 xorl %ebx,%ebx
.Lentropy_more:
 movl $318,%eax
 leaq (%rsp,%rbx),%rdi
 movl $32,%esi
 subq %rbx,%rsi
 xorl %edx,%edx
 syscall
 testq %rax,%rax
 jz .Llocal_fail
 js .Lentropy_error
 addq %rax,%rbx
 cmpq $32,%rbx
 jb .Lentropy_more
 movq (%rsp),%rax
 movq %rax,(%r13)
 movq 8(%rsp),%rax
 movq %rax,8(%r13)
 movq 16(%rsp),%rax
 movq %rax,16(%r13)
 movq 24(%rsp),%rax
 movq %rax,24(%r13)
 movl $32,%eax
 jmp .Llocal_return
.Lentropy_error:
 cmpq $-4,%rax
 je .Lentropy_more
 jmp .Llocal_fail
.Llocal_clock:
 cmpq $8,%r14
 jb .Llocal_fail
 movq $1,8(%r12)
 movq $1,40(%rsp)
 movq %r12,%rdi
 call .Lclock_relative
 testq %rdx,%rdx
 jnz .Llocal_fail
 movq %rax,(%r13)
 movl $8,%eax
 jmp .Llocal_return
.Llocal_fail:
 movq $-1,%rax
.Llocal_return:
 movq $0,(%rsp)
 movq $0,8(%rsp)
 movq $0,16(%rsp)
 movq $0,24(%rsp)
 cmpq $0,40(%rsp)
 je .Llocal_done
 movq $0,8(%r12)
.Llocal_done:
 addq $48,%rsp
 popq %r14
 popq %r13
 popq %r12
 popq %rbx
 popq %rbp
 ret
.size trnm_witness_linux_io_v26_local,.-trnm_witness_linux_io_v26_local
.globl trnm_witness_linux_io_v26_close
.type trnm_witness_linux_io_v26_close,@function
trnm_witness_linux_io_v26_close:
.Lcontext_close_entry:
 testq %rdi,%rdi
 jz .Lclose_invalid
 movabsq $MAGIC,%rax
 cmpq %rax,(%rdi)
 jne .Lclose_invalid
 cmpq $0,8(%rdi)
 jne .Lclose_busy
 pushq %rbx
 pushq %r12
 movq %rdi,%r12
 movq $1,8(%r12)
 movl 16(%r12),%edi
 movl $3,%eax
 syscall
 movq %rax,%rbx
 /* No close retry: an interrupted Linux close can have consumed the fd. */
 movq %r12,%rdi
 xorl %eax,%eax
 movl $512,%ecx
 cld
 rep stosq
 movl $11,%eax
 movq %r12,%rdi
 movl $4096,%esi
 syscall
 orq %rbx,%rax
 setnz %al
 movzbl %al,%eax
 imull $118,%eax
 popq %r12
 popq %rbx
 ret
.Lclose_invalid:
 movl $100,%eax
 ret
.Lclose_busy:
 movl $107,%eax
 ret
.size trnm_witness_linux_io_v26_close,.-trnm_witness_linux_io_v26_close
.globl trnm_witness_linux_io_v26_release
.type trnm_witness_linux_io_v26_release,@function
trnm_witness_linux_io_v26_release:
 jmp .Lcontext_close_entry
.size trnm_witness_linux_io_v26_release,.-trnm_witness_linux_io_v26_release

/* Context, request3554, count, exact deadline, reply3481, capacity, result48. */
.globl trnm_witness_linux_io_v26_transport
.type trnm_witness_linux_io_v26_transport,@function
trnm_witness_linux_io_v26_transport:
 pushq %rbp
 pushq %rbx
 pushq %r12
 pushq %r13
 pushq %r14
 pushq %r15
 movq 56(%rsp),%r15
 subq $24,%rsp
 movq %rdi,%r12
 movq %rsi,%r13
 movq %r8,%r14
 movq %rcx,%rbx
 movq $0,8(%rsp)
 testq %r15,%r15
 jz .Ltransport_done
 movq $255,(%r15)
 movq $1,8(%r15)
 movq $0,16(%r15)
 movq $0,24(%r15)
 movq $0,32(%r15)
 movq $0,40(%r15)
 testq %r12,%r12
 jz .Ltransport_invalid
 testq %r13,%r13
 jz .Ltransport_invalid
 testq %r14,%r14
 jz .Ltransport_invalid
 cmpq $3554,%rdx
 jne .Ltransport_invalid
 cmpq $3481,%r9
 jne .Ltransport_invalid
 movabsq $MAGIC,%rax
 cmpq %rax,(%r12)
 jne .Ltransport_invalid
 cmpq $0,8(%r12)
 jne .Ltransport_busy
 movq $1,8(%r12)
 movq $1,8(%rsp)
.Lwrite_before:
 movq %r12,%rdi
 call .Lclock_relative
 testq %rdx,%rdx
 jnz .Ltransport_clock_error
 movq %rax,40(%r15)
 cmpq %rbx,%rax
 jae .Ltransport_deadline
 movq 24(%r15),%rsi
 movl $3554,%edx
 subq %rsi,%rdx
 addq %r13,%rsi
 movl 16(%r12),%edi
 movl $0x4040,%r10d
 xorl %r8d,%r8d
 xorl %r9d,%r9d
 movl $44,%eax
 syscall
 testq %rax,%rax
 jz .Ltransport_write_zero
 js .Lwrite_error
 addq %rax,24(%r15)
.Lwrite_after:
 /* Preserve the deadline check after the final successful send. */
 movq %r12,%rdi
 call .Lclock_relative
 testq %rdx,%rdx
 jnz .Ltransport_clock_error
 movq %rax,40(%r15)
 cmpq %rbx,%rax
 jae .Ltransport_deadline
 cmpq $3554,24(%r15)
 jne .Lwrite_before
 movq $2,8(%r15)
.Lread_before:
 movq %r12,%rdi
 call .Lclock_relative
 testq %rdx,%rdx
 jnz .Ltransport_clock_error
 movq %rax,40(%r15)
 cmpq %rbx,%rax
 jae .Ltransport_deadline
 movq 32(%r15),%rsi
 movl $3481,%edx
 subq %rsi,%rdx
 addq %r14,%rsi
 movl 16(%r12),%edi
 movl $0x40,%r10d
 xorl %r8d,%r8d
 xorl %r9d,%r9d
 movl $45,%eax
 syscall
 testq %rax,%rax
 jz .Ltransport_eof
 js .Lread_error
 addq %rax,32(%r15)
 cmpq $3481,32(%r15)
 je .Ltransport_complete
.Lread_after:
 movq %r12,%rdi
 call .Lclock_relative
 testq %rdx,%rdx
 jnz .Ltransport_clock_error
 movq %rax,40(%r15)
 cmpq %rbx,%rax
 jae .Ltransport_deadline
 jmp .Lread_before
.Lwrite_error:
 cmpq $-4,%rax
 je .Lwrite_after
 cmpq $-11,%rax
 jne .Ltransport_io_error
 movq %r12,%rdi
 movl $4,%esi
 movq %rbx,%rdx
 call .Lwait_io
 jmp .Lwrite_after
.Lread_error:
 cmpq $-4,%rax
 je .Lread_after
 cmpq $-11,%rax
 jne .Ltransport_io_error
 movq %r12,%rdi
 movl $1,%esi
 movq %rbx,%rdx
 call .Lwait_io
 jmp .Lread_after
.Ltransport_io_error:
 negq %rax
 movq %rax,16(%r15)
 movq $4,(%r15)
 jmp .Ltransport_stamp
.Ltransport_clock_error:
 movq %rdx,16(%r15)
 movq $4,(%r15)
 movq $0,40(%r15)
 jmp .Ltransport_done
.Ltransport_complete:
 /* Complete bytes reach authentication without a final physical deadline refusal. */
 movq $0,(%r15)
 movq $3,8(%r15)
 jmp .Ltransport_stamp
.Ltransport_deadline:
 movq $1,(%r15)
 jmp .Ltransport_stamp
.Ltransport_eof:
 movq $2,(%r15)
 jmp .Ltransport_stamp
.Ltransport_write_zero:
 movq $3,(%r15)
.Ltransport_stamp:
 movq %r12,%rdi
 call .Lclock_relative
 testq %rdx,%rdx
 jnz .Ltransport_clock_error
 movq %rax,40(%r15)
 jmp .Ltransport_done
.Ltransport_invalid:
 movq $22,16(%r15)
 jmp .Ltransport_entry_error
.Ltransport_busy:
 movq $16,16(%r15)
.Ltransport_entry_error:
 movq $4,(%r15)
 movq $0,8(%r15)
.Ltransport_done:
 cmpq $0,8(%rsp)
 je .Ltransport_return
 movq $0,8(%r12)
.Ltransport_return:
 addq $24,%rsp
 popq %r15
 popq %r14
 popq %r13
 popq %r12
 popq %rbx
 popq %rbp
 ret
.size trnm_witness_linux_io_v26_transport,.-trnm_witness_linux_io_v26_transport

/* Readiness is a hint; actual send/recv keeps terminal errno authority. */
.Lwait_io:
 pushq %rbx
 pushq %r12
 pushq %r13
 subq $32,%rsp
 movq %rdi,%r12
 movq %rsi,%r13
 movq %rdx,%rbx
 call .Lclock_relative
 testq %rdx,%rdx
 jnz .Lwait_done
 cmpq %rbx,%rax
 jae .Lwait_done
 movq %rbx,%rcx
 subq %rax,%rcx
 cmpq $1000000,%rcx
 jbe .Lwait_interval
 movl $1000000,%ecx
.Lwait_interval:
 movq $0,8(%rsp)
 movq %rcx,16(%rsp)
 movl 16(%r12),%eax
 movl %eax,(%rsp)
 movw %r13w,4(%rsp)
 movw $0,6(%rsp)
 movl $271,%eax
 movq %rsp,%rdi
 movl $1,%esi
 leaq 8(%rsp),%rdx
 xorl %r10d,%r10d
 xorl %r8d,%r8d
 syscall
 testq %rax,%rax
 jns .Lwait_done
 cmpq $-4,%rax
 je .Lwait_done
 movq %r12,%rdi
 call .Lclock_relative
 testq %rdx,%rdx
 jnz .Lwait_done
 cmpq %rbx,%rax
 jae .Lwait_done
 movq %rbx,%rcx
 subq %rax,%rcx
 cmpq $1000000,%rcx
 jbe .Lwait_sleep
 movl $1000000,%ecx
.Lwait_sleep:
 movq $0,8(%rsp)
 movq %rcx,16(%rsp)
 movl $35,%eax
 leaq 8(%rsp),%rdi
 xorl %esi,%esi
 syscall
.Lwait_done:
 addq $32,%rsp
 popq %r13
 popq %r12
 popq %rbx
 ret
.section .note.GNU-stack,"",@progbits
