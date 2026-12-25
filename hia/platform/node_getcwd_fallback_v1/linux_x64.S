/* Linux x86-64 fixed getcwd fallback transports. HIA selects every action. */
.text
.hidden trnm_node_getcwd_fallback_step_hia_v1
.globl trnm_node_getcwd_fallback_lstat_dot_v1
.type trnm_node_getcwd_fallback_lstat_dot_v1,@function
trnm_node_getcwd_fallback_lstat_dot_v1:
    movq %rdi, %rdx
    movq $-100, %rdi
    leaq .Lcwd_dot(%rip), %rsi
    movl $256, %r10d
    movl $262, %eax
    syscall
    ret
.size trnm_node_getcwd_fallback_lstat_dot_v1,.-trnm_node_getcwd_fallback_lstat_dot_v1
.globl trnm_node_getcwd_fallback_lstat_root_v1
.type trnm_node_getcwd_fallback_lstat_root_v1,@function
trnm_node_getcwd_fallback_lstat_root_v1:
    movq %rdi, %rdx
    movq $-100, %rdi
    leaq .Lcwd_root(%rip), %rsi
    movl $256, %r10d
    movl $262, %eax
    syscall
    ret
.size trnm_node_getcwd_fallback_lstat_root_v1,.-trnm_node_getcwd_fallback_lstat_root_v1
.globl trnm_node_getcwd_fallback_open_parent_v1
.type trnm_node_getcwd_fallback_open_parent_v1,@function
trnm_node_getcwd_fallback_open_parent_v1:
    leaq .Lcwd_parent(%rip), %rsi
    xorl %edx, %edx
    xorl %r10d, %r10d
    movl $257, %eax
    syscall
    ret
.size trnm_node_getcwd_fallback_open_parent_v1,.-trnm_node_getcwd_fallback_open_parent_v1
.globl trnm_node_getcwd_fallback_fstat_v1
.type trnm_node_getcwd_fallback_fstat_v1,@function
trnm_node_getcwd_fallback_fstat_v1:
    movl $5, %eax
    syscall
    ret
.size trnm_node_getcwd_fallback_fstat_v1,.-trnm_node_getcwd_fallback_fstat_v1
.globl trnm_node_getcwd_fallback_getfl_v1
.type trnm_node_getcwd_fallback_getfl_v1,@function
trnm_node_getcwd_fallback_getfl_v1:
    movl $3, %esi
    xorl %edx, %edx
    movl $72, %eax
    syscall
    ret
.size trnm_node_getcwd_fallback_getfl_v1,.-trnm_node_getcwd_fallback_getfl_v1
.globl trnm_node_getcwd_fallback_setfd_v1
.type trnm_node_getcwd_fallback_setfd_v1,@function
trnm_node_getcwd_fallback_setfd_v1:
    movl $2, %esi
    movl $1, %edx
    movl $72, %eax
    syscall
    ret
.size trnm_node_getcwd_fallback_setfd_v1,.-trnm_node_getcwd_fallback_setfd_v1
.globl trnm_node_getcwd_fallback_entry_stat_v1
.type trnm_node_getcwd_fallback_entry_stat_v1,@function
trnm_node_getcwd_fallback_entry_stat_v1:
    movl $256, %r10d
    movl $262, %eax
    syscall
    ret
.size trnm_node_getcwd_fallback_entry_stat_v1,.-trnm_node_getcwd_fallback_entry_stat_v1
.globl trnm_node_getcwd_fallback_rewind_v1
.type trnm_node_getcwd_fallback_rewind_v1,@function
trnm_node_getcwd_fallback_rewind_v1:
    xorl %esi, %esi
    xorl %edx, %edx
    movl $8, %eax
    syscall
    ret
.size trnm_node_getcwd_fallback_rewind_v1,.-trnm_node_getcwd_fallback_rewind_v1
.globl trnm_node_getcwd_fallback_close_v1
.type trnm_node_getcwd_fallback_close_v1,@function
trnm_node_getcwd_fallback_close_v1:
    movl $3, %eax
    syscall
    ret
.size trnm_node_getcwd_fallback_close_v1,.-trnm_node_getcwd_fallback_close_v1
.section .rodata
.Lcwd_dot: .asciz "."
.Lcwd_root: .asciz "/"
.Lcwd_parent: .asciz ".."
.section .note.GNU-stack,"",@progbits
