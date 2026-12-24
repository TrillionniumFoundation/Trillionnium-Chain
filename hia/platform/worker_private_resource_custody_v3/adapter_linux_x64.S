/* Linux x86-64 resource custody only, explicitly platform ISA.
 * No business decisions, replay, clock sampling, append or poison-bit writes.
 * Actual File helpers and the one native context come from the unchanged v2
 * owner. Rust holds its real MutexGuard before this resource acquisition.
 * Token: magic/version/context/fd/held at 0/8/16/24/32; metadata at 64.
 */
.intel_syntax noprefix
.set CUSTODY_MAGIC,0x3330545355435057
.set RELEASE_MAGIC,0x33304c4552435057
.set STDIO_TAG,0x100000000
.set RUSTIX_TAG,0x200000000
.set ABI_TAG,0x400000000
.set ALLOC_TAG,0x500000000
.hidden wpm_context,wpm_context_acquire,wpm_context_release,wpm_file_metadata,wpm_file_close
.macro SAVE
 push rbx
 push rbp
 push r12
 push r13
 push r14
 push r15
 sub rsp,40
.endm
.macro RETURN
 add rsp,40
 pop r15
 pop r14
 pop r13
 pop r12
 pop rbp
 pop rbx
 ret
.endm
.section .text
.globl trnm_worker_private_resource_acquire_v3
.type trnm_worker_private_resource_acquire_v3,@function
trnm_worker_private_resource_acquire_v3:
 SAVE
 mov r12,rdi
 mov r13,rsi
 mov r14,rdx
 test r14,r14
 jz custody_bad_acquire
 mov qword ptr [r14],0
 test r13,r13
 jz custody_bad_acquire
 lea rax,[rip+wpm_context]
 cmp r12,rax
 jne custody_bad_acquire
 xor edi,edi
 mov esi,4096
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 cmp rax,-4095
 jae custody_allocate_error
 mov r15,rax
 movabs rax,CUSTODY_MAGIC
 mov [r15],rax
 mov qword ptr [r15+8],3
 mov [r15+16],r12
 mov qword ptr [r15+24],-1
 mov rdi,r12
 call wpm_context_acquire
 mov qword ptr [r15+32],1
 mov edi,-100
 mov rsi,r13
 mov edx,0xa8442
 mov r10d,384
 mov eax,257
 syscall
 test rax,rax
 js custody_rustix_error
 mov [r15+24],rax
 mov rdi,rax
 mov esi,2
 mov eax,73
 syscall
 test rax,rax
 js custody_rustix_error
 mov rdi,[r15+24]
 lea rsi,[rip+custody_empty]
 mov edx,0x1000
 lea rcx,[r15+64]
 call wpm_file_metadata
 test rax,rax
 js custody_stdio_error
 mov [r14],r15
 xor eax,eax
 RETURN
custody_rustix_error:
 neg rax
 movabs rdx,RUSTIX_TAG
 or rax,rdx
 jmp custody_acquire_cleanup
custody_stdio_error:
 neg rax
 movabs rdx,STDIO_TAG
 or rax,rdx
custody_acquire_cleanup:
 mov [rsp],rax
 cmp qword ptr [r15+24],-1
 je custody_acquire_release_context
 mov rdi,[r15+24]
 call wpm_file_close
custody_acquire_release_context:
 mov rdi,r12
 call wpm_context_release
 mov rdi,r15
 mov esi,4096
 mov eax,11
 syscall
 mov rax,[rsp]
 RETURN
custody_allocate_error:
 neg rax
 movabs rdx,ALLOC_TAG
 or rax,rdx
 RETURN
custody_bad_acquire:
 movabs rax,ABI_TAG+3
 RETURN
.size trnm_worker_private_resource_acquire_v3,.-trnm_worker_private_resource_acquire_v3

.globl trnm_worker_private_resource_release_v3
.type trnm_worker_private_resource_release_v3,@function
trnm_worker_private_resource_release_v3:
 SAVE
 mov r12,rdi
 mov r13,rsi
 test r12,r12
 jz custody_bad_release
 test r13,r13
 jz custody_bad_release
 movabs rax,CUSTODY_MAGIC
 cmp [r12],rax
 jne custody_bad_release
 cmp qword ptr [r12+8],3
 jne custody_bad_release
 cmp qword ptr [r12+32],1
 jne custody_bad_release
 lea r14,[rip+wpm_context]
 cmp [r12+16],r14
 jne custody_bad_release
 mov r15,[r12+24]
 test r15,r15
 js custody_bad_release
 /* A valid release consumes ownership before any cleanup. In particular,
  * failed munmap must not leave a token able to close a reused descriptor.
  * Early ABI refusals above leave the token unchanged. */
 mov qword ptr [r12+32],0
 mov qword ptr [r12+24],-1
 mov qword ptr [r12+16],0
 mov rdi,r13
 xor eax,eax
 mov ecx,8
 rep stosq
 movabs rax,RELEASE_MAGIC
 mov [r13],rax
 mov qword ptr [r13+8],3
 mov eax,dword ptr [r14+16]
 mov [r13+24],rax
 mov rdi,r15
 call wpm_file_close
 mov [r13+16],rax
 mov eax,dword ptr [r14+16]
 mov [r13+32],rax
 /* Observe close before releasing the still-held native context. No open or
  * allocation occurs between the real close and this F_GETFD observation. */
 mov rdi,r15
 mov esi,1
 xor edx,edx
 mov eax,72
 syscall
 mov [r13+40],rax
 mov rdi,r14
 call wpm_context_release
 mov eax,dword ptr [r14+16]
 mov [r13+48],rax
 mov rdi,r12
 mov esi,4096
 mov eax,11
 syscall
 mov [r13+56],rax
 test rax,rax
 js custody_release_errno
 mov rax,[r13+16]
 test rax,rax
 js custody_release_errno
 xor eax,eax
 RETURN
custody_release_errno:
 neg rax
 movabs rdx,STDIO_TAG
 or rax,rdx
 RETURN
custody_bad_release:
 movabs rax,ABI_TAG+3
 RETURN
.size trnm_worker_private_resource_release_v3,.-trnm_worker_private_resource_release_v3

.globl trnm_worker_private_resource_fd_v3
.type trnm_worker_private_resource_fd_v3,@function
trnm_worker_private_resource_fd_v3:
 test rdi,rdi
 jz custody_bad_fd
 movabs rax,CUSTODY_MAGIC
 cmp [rdi],rax
 jne custody_bad_fd
 cmp qword ptr [rdi+8],3
 jne custody_bad_fd
 cmp qword ptr [rdi+32],1
 jne custody_bad_fd
 mov rax,[rdi+24]
 ret
custody_bad_fd:
 mov rax,-1
 ret
.size trnm_worker_private_resource_fd_v3,.-trnm_worker_private_resource_fd_v3

.globl trnm_worker_private_resource_metadata_v3
.type trnm_worker_private_resource_metadata_v3,@function
trnm_worker_private_resource_metadata_v3:
 test rdi,rdi
 jz custody_bad_metadata
 test rsi,rsi
 jz custody_bad_metadata
 movabs rax,CUSTODY_MAGIC
 cmp [rdi],rax
 jne custody_bad_metadata
 cmp qword ptr [rdi+8],3
 jne custody_bad_metadata
 cmp qword ptr [rdi+32],1
 jne custody_bad_metadata
 mov rax,rdi
 mov rdi,rsi
 lea rsi,[rax+64]
 mov ecx,18
 rep movsq
 xor eax,eax
 ret
custody_bad_metadata:
 movabs rax,ABI_TAG+3
 ret
.size trnm_worker_private_resource_metadata_v3,.-trnm_worker_private_resource_metadata_v3

.globl trnm_worker_private_resource_context_state_v3
.type trnm_worker_private_resource_context_state_v3,@function
trnm_worker_private_resource_context_state_v3:
 lea rax,[rip+wpm_context]
 cmp rdi,rax
 jne custody_bad_state
 mov eax,dword ptr [rdi+16]
 ret
custody_bad_state:
 mov rax,-1
 ret
.size trnm_worker_private_resource_context_state_v3,.-trnm_worker_private_resource_context_state_v3
.section .rodata
custody_empty: .byte 0
.section .note.GNU-stack,"",@progbits
