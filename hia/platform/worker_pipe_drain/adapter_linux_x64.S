/* Actual fcntl/read/EOF-close owner for the unchanged Worker drain helpers.
 * The two read ends are transferred by a successful adoption. This owner
 * neither spawns nor signals processes and never supplies a process deadline.
 * C ABI callers retain exclusive access while preparing, draining or releasing.
 */
.intel_syntax noprefix
.text
.globl _start
.set MAGIC,0x314e574f45504950
.set MEMORY,16781312
.set BUDGET,8388608
.set O_BUDGET,16
.set O_FDS,24
.set O_LENGTHS,40
.set O_PREPARED,56
.set O_BUFFERS,64
.macro SAVE amount
 push rbx
 push rbp
 push r12
 push r13
 push r14
 push r15
 sub rsp,\amount
.endm
.macro RESTORE amount
 add rsp,\amount
 pop r15
 pop r14
 pop r13
 pop r12
 pop rbp
 pop rbx
 ret
.endm
.macro CHECK failure
 test rdi,rdi
 jz \failure
 movabs rax,MAGIC
 cmp [rdi],rax
 jne \failure
.endm
_start:
 cmp qword ptr [rsp],1
 jne protocol_failure
 sub rsp,128
 xor r12d,r12d
normal_request:
 xor r14d,r14d
normal_read:
 xor edi,edi
 lea rsi,[rsp+r14]
 mov edx,16
 sub rdx,r14
 xor eax,eax
 syscall
 cmp rax,-4
 je normal_read
 test rax,rax
 js execution_failure
 jz normal_eof
 add r14,rax
 cmp r14,16
 jb normal_read
 cmp qword ptr [rsp],1
 je normal_adopt
 test r12,r12
 jz protocol_failure
 mov rdi,r12
 cmp qword ptr [rsp],2
 je normal_prepare
 cmp qword ptr [rsp],3
 je normal_out
 cmp qword ptr [rsp],4
 je normal_err
 cmp qword ptr [rsp],5
 je normal_both
 cmp qword ptr [rsp],6
 je normal_state
 cmp qword ptr [rsp],7
 je normal_release
 jmp protocol_failure
normal_adopt:
 test r12,r12
 jnz protocol_failure
 movsxd rdi,dword ptr [rsp+8]
 movsxd rsi,dword ptr [rsp+12]
 call pipe_adopt
 test rax,rax
 jz protocol_failure
 mov r12,rax
 xor eax,eax
 jmp normal_publish
normal_prepare:
 call pipe_prepare
 jmp normal_publish
normal_out:
 xor esi,esi
 call pipe_step
 jmp normal_publish
normal_err:
 mov esi,1
 call pipe_step
 jmp normal_publish
normal_both:
 call pipe_both
 jmp normal_publish
normal_state:
 xor eax,eax
 jmp normal_publish
normal_release:
 call pipe_release
 test rax,rax
 jnz execution_failure
 xor r12d,r12d
normal_publish:
 mov [rsp+24],rax
 movabs rax,0x3130303050495057
 mov [rsp+16],rax
 lea rdi,[rsp+32]
 xor eax,eax
 mov ecx,10
 cld
 rep stosq
 test r12,r12
 jz normal_header
 mov rdi,r12
 lea rsi,[rsp+32]
 call pipe_snapshot
normal_header:
 lea rsi,[rsp+16]
 mov edx,96
 call write_exact
 test r12,r12
 jz normal_request
 mov rdi,r12
 xor esi,esi
 call pipe_view
 mov rsi,rax
 call write_exact
 mov rdi,r12
 mov esi,1
 call pipe_view
 mov rsi,rax
 call write_exact
 jmp normal_request
normal_eof:
 test r14,r14
 jnz protocol_failure
 test r12,r12
 jz success_exit
 mov rdi,r12
 call pipe_release
 test rax,rax
 jnz execution_failure
success_exit:
 xor edi,edi
 jmp exit_process
write_exact:
 test rdx,rdx
 jz write_done
 mov edi,1
 mov eax,1
 syscall
 cmp rax,-4
 je write_exact
 test rax,rax
 jle execution_failure
 add rsi,rax
 sub rdx,rax
 jmp write_exact
write_done:
 ret
protocol_failure:
 mov edi,64
 jmp exit_process
execution_failure:
 mov edi,71
exit_process:
 mov eax,231
 syscall
 ud2

/* Valid fd or -1 (empty Option); duplicate live owners are an ABI refusal.
 * On NULL no ownership transfers. Allocation is an explicit ABI boundary,
 * not a claim about Rust Vec allocator-failure equivalence. */
.org 0x400
pipe_adopt:
 cmp rdi,-1
 jl adopt_bad
 cmp rsi,-1
 jl adopt_bad
 cmp rdi,0x7fffffff
 jg adopt_bad
 cmp rsi,0x7fffffff
 jg adopt_bad
 cmp rdi,rsi
 jne adopt_distinct
 cmp rdi,-1
 jne adopt_bad
adopt_distinct:
 push rbx
 push rbp
 mov rbx,rdi
 mov rbp,rsi
 xor edi,edi
 mov esi,MEMORY
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 cmp rax,-4095
 jae adopt_failed
 movabs rdx,MAGIC
 mov [rax],rdx
 mov qword ptr [rax+8],MEMORY
 mov qword ptr [rax+O_BUDGET],BUDGET
 mov [rax+O_FDS],rbx
 mov [rax+O_FDS+8],rbp
 lea rdx,[rax+4096]
 mov [rax+O_BUFFERS],rdx
 add rdx,BUDGET
 mov [rax+O_BUFFERS+8],rdx
 pop rbp
 pop rbx
 ret
adopt_failed:
 pop rbp
 pop rbx
adopt_bad:
 xor eax,eax
 ret

/* Complete original nonblocking(): GETFL, then SETFL(flags|NONBLOCK).
 * Typed rustix errors are category 2; neither syscall retries EINTR. */
.org 0x600
pipe_nonblocking:
 test rdi,rdi
 js argument_error
 cmp rdi,0x7fffffff
 jg argument_error
 mov r8,rdi
 mov esi,3
 mov eax,72
 syscall
 test rax,rax
 js nonblock_error
 mov rdx,rax
 or rdx,0x800
 mov rdi,r8
 mov esi,4
 mov eax,72
 syscall
 test rax,rax
 js nonblock_error
 xor eax,eax
 ret
nonblock_error:
 neg rax
 mov rdx,2
 shl rdx,32
 or rax,rdx
 ret

.org 0x700
pipe_prepare:
 CHECK argument_error
 push rbx
 mov rbx,rdi
 mov rdi,[rbx+O_FDS]
 cmp rdi,-1
 je prepare_stderr
 call pipe_nonblocking
 test rax,rax
 jnz prepare_return
prepare_stderr:
 mov rdi,[rbx+O_FDS+8]
 cmp rdi,-1
 je prepare_done
 call pipe_nonblocking
 test rax,rax
 jnz prepare_return
prepare_done:
 mov qword ptr [rbx+O_PREPARED],1
 xor eax,eax
prepare_return:
 pop rbx
 ret
argument_error:
 mov rax,4
 shl rax,32
 ret

/* Complete original drain(): exactly eight read attempts, each 8192 bytes.
 * EINTR uses one attempt. A read exceeding remaining is consumed but never
 * appended or subtracted. EOF closes the actual Option<File> immediately. */
.org 0x900
pipe_step:
 CHECK argument_error
 cmp rsi,1
 ja argument_error
 cmp qword ptr [rdi+O_FDS+rsi*8],-1
 je step_absent
 cmp qword ptr [rdi+O_PREPARED],1
 jne argument_error
 SAVE 8200
 mov r12,rdi
 mov r13,rsi
 lea rbp,[r12+O_FDS+r13*8]
 xor r14d,r14d
 xor r15d,r15d
 mov rdi,rsp
 mov ecx,1024
 xor eax,eax
 cld
 rep stosq
step_loop:
 cmp r15,8
 jae step_done
 inc r15
 inc qword ptr [r12+80+r13*8]
 mov rdi,[rbp]
 mov rsi,rsp
 mov edx,8192
 xor eax,eax
 syscall
 test rax,rax
 js step_read_error
 jz step_eof
 cmp rax,[r12+O_BUDGET]
 ja step_limit
 sub [r12+O_BUDGET],rax
 mov rdi,[r12+O_BUFFERS+r13*8]
 add rdi,[r12+O_LENGTHS+r13*8]
 add [r12+O_LENGTHS+r13*8],rax
 mov rcx,rax
 mov rsi,rsp
 cld
 rep movsb
 mov r14d,1
 jmp step_loop
step_read_error:
 cmp rax,-4
 je step_loop
 cmp rax,-11
 je step_done
 neg rax
 mov rdx,1
 shl rdx,32
 or rax,rdx
 jmp step_return
step_limit:
 mov rax,3
 shl rax,32
 jmp step_return
step_eof:
 mov rdi,[rbp]
 call checked_file_close
 mov qword ptr [rbp],-1
 mov r14d,1
step_done:
 mov rax,r14
step_return:
 RESTORE 8200
step_absent:
 xor eax,eax
 ret

/* Same original stdout-before-stderr ordering. On error stderr is untouched. */
.org 0xc00
pipe_both:
 push rbx
 push rbp
 sub rsp,8
 mov rbx,rdi
 xor esi,esi
 call pipe_step
 mov rbp,rax
 shr rax,32
 jnz both_first_error
 mov rdi,rbx
 mov esi,1
 call pipe_step
 mov rdx,rax
 shr rdx,32
 jnz both_return
 shl rax,1
 or rax,rbp
 jmp both_return
both_first_error:
 mov rax,rbp
both_return:
 add rsp,8
 pop rbp
 pop rbx
 ret

/* Independent immutable view, borrowed until this owner is mutated/released. */
.org 0xd00
pipe_view:
 CHECK view_empty
 cmp rsi,1
 ja view_empty
 mov rax,[rdi+O_BUFFERS+rsi*8]
 mov rdx,[rdi+O_LENGTHS+rsi*8]
 ret
view_empty:
 xor eax,eax
 xor edx,edx
 ret

/* Ten little-endian u64 observations, including actual read attempts. */
.org 0xe00
pipe_snapshot:
 CHECK argument_error
 test rsi,rsi
 jz argument_error
 mov rax,[rdi]
 mov [rsi],rax
 mov rax,[rdi+O_BUDGET]
 mov [rsi+8],rax
 mov rax,[rdi+O_FDS]
 mov [rsi+16],rax
 mov rax,[rdi+O_FDS+8]
 mov [rsi+24],rax
 mov rax,[rdi+O_LENGTHS]
 mov [rsi+32],rax
 mov rax,[rdi+O_LENGTHS+8]
 mov [rsi+40],rax
 mov rax,[rdi+O_PREPARED]
 mov [rsi+48],rax
 mov rax,[rdi+8]
 mov [rsi+56],rax
 mov rax,[rdi+80]
 mov [rsi+64],rax
 mov rax,[rdi+88]
 mov [rsi+72],rax
 xor eax,eax
 ret

.org 0xf00
pipe_release:
 CHECK argument_error
 push rbx
 mov rbx,rdi
 mov rdi,[rbx+O_FDS]
 cmp rdi,-1
 je release_stderr
 call checked_file_close
 mov qword ptr [rbx+O_FDS],-1
release_stderr:
 mov rdi,[rbx+O_FDS+8]
 cmp rdi,-1
 je release_memory
 call checked_file_close
 mov qword ptr [rbx+O_FDS+8],-1
release_memory:
 mov rdi,rbx
 mov esi,MEMORY
 mov eax,11
 syscall
 pop rbx
 test rax,rax
 js nonblock_error
 ret

/* The same debug-profile File/OwnedFd guard as the retained original.
 * Close errors are ignored; EBADF from the pre-close validity probe aborts.
 */
.org 0x1100
checked_file_close:
 mov esi,1
 mov eax,72
 syscall
 cmp rax,-9
 je io_safety_abort
 mov eax,3
 syscall
 ret
io_safety_abort:
 sub rsp,64
 mov rdi,rsp
 xor eax,eax
 mov ecx,8
 cld
 rep stosq
 mov edi,6
 mov rsi,rsp
 xor edx,edx
 mov r10d,8
 mov eax,13
 syscall
 mov qword ptr [rsp+40],32
 mov edi,1
 lea rsi,[rsp+40]
 xor edx,edx
 mov r10d,8
 mov eax,14
 syscall
 mov eax,39
 syscall
 mov r8d,eax
 mov eax,186
 syscall
 mov esi,eax
 mov edi,r8d
 mov edx,6
 mov eax,234
 syscall
 mov edi,134
 jmp exit_process
