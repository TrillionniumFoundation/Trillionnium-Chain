/* Complete private manual transaction. This is an explicitly reviewed ISA
 * platform adapter: filesystem, descriptor lifetime, path representation,
 * synchronization and error transport. Line/domain decisions call genuine HIA.
 * No JSON/history decoder, 100000-record cap, runtime Rust or Python proxy.
 */
.intel_syntax noprefix
.set STDIOTAG,0x100000000
.set RUSTIXTAG,0x200000000
.set SEMANTICTAG,0x300000000
.set ABITAG,0x400000000
.set ALLOCTAG,0x500000000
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
.include "owner_context.S"
.include "file_offsets.inc"
.globl wpm_file_metadata,wpm_file_close,wpm_create_dirs,wpm_path_parent,wpm_statx_state
.hidden wpm_file_metadata,wpm_file_close,wpm_create_dirs,wpm_path_parent,wpm_statx_state
.set wpm_create_dirs,wjl_create_dirs
.set wpm_path_parent,wjl_parent_length
.set wpm_statx_state,shared_statx_state
.section .text
.hidden wpm_policy_hia
.globl trnm_worker_private_manual_append_v1
.type trnm_worker_private_manual_append_v1,@function
trnm_worker_private_manual_append_v1:
 SAVE 584
 mov [rsp],rdi
 mov [rsp+8],rsi
 mov [rsp+16],rdx
 mov [rsp+24],rcx
 mov [rsp+32],r8
 mov [rsp+40],r9
 mov qword ptr [rsp+48],-1
 mov qword ptr [rsp+56],-1
 mov qword ptr [rsp+64],0
 mov qword ptr [rsp+88],0
 mov qword ptr [rsp+112],0
 mov qword ptr [rsp+120],0
 mov rdi,r9
 xor eax,eax
 mov ecx,16
 cld
 rep stosq
 movabs rax,0x31304d5052574e54
 mov [r9],rax
 mov qword ptr [r9+8],1
 movabs rax,0x8000000000000000
 mov [r9+72],rax
 mov [r9+80],rax
 lea rax,[rip+wpm_context]
 cmp [rsp],rax
 jne wpm_bad_context
 lea rdi,[rsp+160]
 xor eax,eax
 mov ecx,12
 rep stosq
 mov qword ptr [r9+16],1
 xor eax,eax
 call wpm_policy_call
 test eax,eax
 jnz wpm_policy_error
 /* Path::parent Some is separate from an empty prefix. */
 mov rdi,[rsp+8]
 mov rsi,[rsp+16]
 call wjl_parent_length
 mov [rsp+72],rax
 mov [rsp+80],rcx
 test rcx,rcx
 jz wpm_after_parent
 mov rsi,rax
 inc rsi
 jz wpm_allocate_overflow
 test rsi,rsi
 js wpm_allocate_overflow
 mov [rsp+104],rsi
 call wpm_map
 cmp rax,-4095
 jae wpm_alloc_errno
 mov [rsp+64],rax
 mov rdi,rax
 mov rsi,[rsp+8]
 mov rcx,[rsp+72]
 rep movsb
 mov byte ptr [rdi],0
 mov rbx,[rsp+40]
 mov qword ptr [rbx+16],2
 mov rdi,[rsp+64]
 mov rsi,[rsp+72]
 call wjl_create_dirs
 test rax,rax
 jz wpm_after_parent
 movabs rdx,SEMANTICTAG+6
 cmp rax,rdx
 jne wpm_failure
 movabs rax,STDIOTAG+65538
 jmp wpm_failure
wpm_after_parent:
 mov rbx,[rsp+40]
 mov qword ptr [rbx+16],3
 mov rdi,[rsp]
 call wpm_context_acquire
 mov qword ptr [rsp+112],1
 mov qword ptr [rbx+16],4
 /* rustix validates NUL only after directory creation and local lock. */
 mov rdi,[rsp+8]
 mov rcx,[rsp+16]
 test rcx,rcx
 jz wpm_path_copy
 xor eax,eax
 repne scasb
 je wpm_path_nul
wpm_path_copy:
 mov rsi,[rsp+16]
 inc rsi
 jz wpm_allocate_overflow
 test rsi,rsi
 js wpm_allocate_overflow
 mov [rsp+96],rsi
 call wpm_map
 cmp rax,-4095
 jae wpm_alloc_errno
 mov [rsp+88],rax
 mov rdi,rax
 mov rsi,[rsp+8]
 mov rcx,[rsp+16]
 rep movsb
 mov byte ptr [rdi],0
 mov edi,-100
 mov rsi,[rsp+88]
 /* Pinned rustix 1.1.6 linux_raw::openat also sets O_LARGEFILE (0x8000). */
 mov edx,0xa8442
 mov r10d,384
 mov eax,257
 syscall
 test rax,rax
 js wpm_rustix_errno
 mov [rsp+48],rax
 mov qword ptr [rbx+16],5
 mov rdi,rax
 mov esi,2
 mov eax,73
 syscall
 test rax,rax
 js wpm_rustix_errno
 mov qword ptr [rbx+16],6
 mov rdi,[rsp+48]
 lea rsi,[rip+wpm_empty]
 mov edx,0x1000
 lea rcx,[rsp+256]
 call wpm_file_metadata
 test rax,rax
 js wpm_std_errno
 /* Marshal actual normalized metadata into the pure HIA state. */
 mov eax,107
 syscall
 mov [rsp+168],rax
 mov eax,dword ptr [rsp+280]
 mov [rsp+176],rax
 mov rax,[rsp+272]
 mov [rsp+184],rax
 mov eax,dword ptr [rsp+284]
 mov [rsp+192],rax
 mov rax,[rsp+304]
 mov [rsp+200],rax
 mov [rbx+40],rax
 mov rax,[rsp+256]
 mov [rsp+208],rax
 mov [rbx+56],rax
 mov rax,[rsp+264]
 mov [rsp+216],rax
 mov [rbx+64],rax
 mov qword ptr [rbx+16],7
 mov eax,1
 call wpm_policy_call
 test eax,eax
 jnz wpm_policy_error
 mov qword ptr [rbx+16],8
 mov eax,2
 call wpm_policy_call
 cmp eax,256
 je wpm_tail_required
 test eax,eax
 jnz wpm_policy_error
 jmp wpm_seek_end
wpm_tail_required:
 mov qword ptr [rbx+16],9
 mov rdi,[rsp+48]
 mov rsi,-1
 mov edx,2
 mov eax,8
 syscall
 test rax,rax
 js wpm_std_errno
 mov qword ptr [rbx+16],10
wpm_tail_read:
 mov rdi,[rsp+48]
 lea rsi,[rsp+136]
 mov edx,1
 xor eax,eax
 syscall
 cmp rax,-4
 je wpm_tail_read
 test rax,rax
 js wpm_std_errno
 jz wpm_read_eof
 movzx eax,byte ptr [rsp+136]
 mov [rsp+240],rax
 mov qword ptr [rbx+16],11
 mov eax,3
 call wpm_policy_call
 test eax,eax
 jnz wpm_policy_error
wpm_seek_end:
 mov qword ptr [rbx+16],12
 mov rdi,[rsp+48]
 xor esi,esi
 mov edx,2
 mov eax,8
 syscall
 test rax,rax
 js wpm_std_errno
 mov qword ptr [rbx+16],13
 mov r12,[rsp+24]
 mov r13,[rsp+32]
wpm_write_line:
 test r13,r13
 jz wpm_write_newline
 mov rdi,[rsp+48]
 mov rsi,r12
 mov rdx,r13
 mov eax,1
 syscall
 cmp rax,-4
 je wpm_write_line
 test rax,rax
 js wpm_std_errno
 jz wpm_write_zero
 add r12,rax
 sub r13,rax
 add [rbx+48],rax
 jmp wpm_write_line
wpm_write_newline:
 mov qword ptr [rbx+16],14
wpm_write_newline_retry:
 mov rdi,[rsp+48]
 lea rsi,[rip+wpm_lf]
 mov edx,1
 mov eax,1
 syscall
 cmp rax,-4
 je wpm_write_newline_retry
 test rax,rax
 js wpm_std_errno
 jz wpm_write_zero
 add [rbx+48],rax
 mov qword ptr [rbx+16],15
wpm_sync_file:
 mov rdi,[rsp+48]
 mov eax,74
 syscall
 cmp rax,-4
 je wpm_sync_file
 test rax,rax
 js wpm_std_errno
 mov qword ptr [rbx+96],1
 mov qword ptr [rbx+16],16
 mov edi,-100
 mov rsi,[rsp+88]
 mov edx,0x100
 lea rcx,[rsp+400]
 call wpm_file_metadata
 test rax,rax
 js wpm_std_errno
 mov rax,[rsp+400]
 mov [rsp+224],rax
 mov rax,[rsp+408]
 mov [rsp+232],rax
 mov qword ptr [rbx+16],17
 mov eax,4
 call wpm_policy_call
 test eax,eax
 jnz wpm_policy_error
 cmp qword ptr [rsp+80],0
 je wpm_success
 mov qword ptr [rbx+16],18
wpm_parent_open:
 mov edi,-100
 mov rsi,[rsp+64]
 mov edx,0x80000
 xor r10d,r10d
 mov eax,257
 syscall
 cmp rax,-4
 je wpm_parent_open
 test rax,rax
 js wpm_std_errno
 mov [rsp+56],rax
 mov qword ptr [rbx+16],19
wpm_parent_sync:
 mov rdi,[rsp+56]
 mov eax,74
 syscall
 cmp rax,-4
 je wpm_parent_sync
 test rax,rax
 js wpm_std_errno
 mov qword ptr [rbx+104],1
wpm_success:
 mov qword ptr [rbx+16],20
 xor eax,eax
 jmp wpm_failure
wpm_policy_error:
 cmp eax,101
 je wpm_bad_line_abi
 movabs rdx,SEMANTICTAG
 or rax,rdx
 jmp wpm_failure
wpm_bad_line_abi:
 movabs rax,ABITAG+2
 jmp wpm_failure
wpm_bad_context:
 movabs rax,ABITAG+1
 jmp wpm_failure
wpm_path_nul:
 mov rax,-22
wpm_rustix_errno:
 neg rax
 movabs rdx,RUSTIXTAG
 or rax,rdx
 jmp wpm_failure
wpm_std_errno:
 neg rax
 movabs rdx,STDIOTAG
 or rax,rdx
 jmp wpm_failure
wpm_read_eof:
 movabs rax,STDIOTAG+65537
 jmp wpm_failure
wpm_write_zero:
 movabs rax,STDIOTAG+65536
 jmp wpm_failure
wpm_allocate_overflow:
 mov rax,-12
wpm_alloc_errno:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
wpm_failure:
 mov [rsp+120],rax
 mov rbx,[rsp+40]
 mov edx,eax
 mov [rbx+32],rdx
 shr rax,32
 mov [rbx+24],rax
 /* Exact drop order: parent temporary, file, local lock; close errors ignored
  * for the primary result but actual close returns remain observable. */
 cmp qword ptr [rsp+56],-1
 je wpm_close_file
 mov rdi,[rsp+56]
 call wpm_file_close
 mov [rbx+80],rax
wpm_close_file:
 cmp qword ptr [rsp+48],-1
 je wpm_release_mutex
 mov rdi,[rsp+48]
 call wpm_file_close
 mov [rbx+72],rax
wpm_release_mutex:
 cmp qword ptr [rsp+112],0
 je wpm_free_paths
 mov rdi,[rsp]
 call wpm_context_release
 mov qword ptr [rbx+88],1
wpm_free_paths:
 cmp qword ptr [rsp+88],0
 je wpm_free_parent
 mov rdi,[rsp+88]
 mov rsi,[rsp+96]
 mov eax,11
 syscall
wpm_free_parent:
 cmp qword ptr [rsp+64],0
 je wpm_return
 mov rdi,[rsp+64]
 mov rsi,[rsp+104]
 mov eax,11
 syscall
wpm_return:
 mov rax,[rsp+120]
 RESTORE 584
.size trnm_worker_private_manual_append_v1,.-trnm_worker_private_manual_append_v1

/* Internal helper addresses include the caller's return slot. */
wpm_policy_call:
 mov [rsp+168],rax
 mov rdi,[rsp+32]
 mov rsi,[rsp+40]
 lea rdx,[rsp+552]
 mov ecx,32
 lea r8,[rsp+168]
 mov r9d,96
 sub rsp,8
 call wpm_policy_hia
 add rsp,8
 ret
wpm_map:
 xor edi,edi
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 ret

.include "directory_helpers.inc"
.section .rodata
wpm_empty: .byte 0
wpm_lf: .byte 10
.section .wpm_file_rx,"ax",@progbits
.balign 4096
wpm_file_image:
.incbin "file-image.rx"
.section .wpm_file_rw,"aw",@progbits
.balign 4096
.incbin "file-image.rw"
.section .note.GNU-stack,"",@progbits
