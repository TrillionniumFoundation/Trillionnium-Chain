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
.set INVARIANTTAG,0x700000000
.hidden wpm_context,wpm_context_acquire,wpm_context_release
.hidden wpm_file_metadata,wpm_file_close,wpm_create_dirs,wpm_path_parent
.hidden wpm_policy_hia,wms_prepare_hia,wms_record_hia,wms_template_hia,wms_encode_hia
/* Versioned platform ABI and resource custody only. The actual raw policy,
 * templates, record construction and serialization remain genuine HIA.
 * Owned 4096-byte frame: raw locals [0,584), typed [1024,1368), raw result
 * [2048,2176), typed result [2304,2560), control [3000,3072).
 * Resources release before the real Rust guard. Typed outer mappings then
 * release through destroy; no caller stack, callback or unwind crosses FFI.
 */
.set MANUAL_MAGIC,0x34304b54434d5057
.set MANUAL_VIEW_MAGIC,0x34305756434d5057
.set MANUAL_RELEASE_MAGIC,0x3430524c434d5057
.section .text
.globl trnm_worker_private_raw_prepare_v4
.type trnm_worker_private_raw_prepare_v4,@function
trnm_worker_private_raw_prepare_v4:
 SAVE 56
 mov qword ptr [rsp+48],1
 jmp wmc_prepare
.size trnm_worker_private_raw_prepare_v4,.-trnm_worker_private_raw_prepare_v4
.globl trnm_worker_private_typed_prepare_v4
.type trnm_worker_private_typed_prepare_v4,@function
trnm_worker_private_typed_prepare_v4:
 SAVE 56
 mov qword ptr [rsp+48],2
wmc_prepare:
 mov [rsp],rdi
 mov [rsp+8],rsi
 mov [rsp+16],rdx
 mov [rsp+24],rcx
 mov [rsp+32],r8
 mov [rsp+40],r9
 lea rax,[rip+wpm_context]
 cmp rdi,rax
 jne wmc_bad
 test r9,r9
 jz wmc_bad
 test r9,7
 jnz wmc_bad
 test rsi,rsi
 jz wmc_bad
 test rcx,rcx
 jz wmc_bad
 mov esi,4096
 call wmc_raw_map
 cmp rax,-4095
 jae wmc_allocation
 mov rbp,rax
 mov rdi,rax
 mov rsi,rsp
 mov ecx,5
 cld
 rep movsq
 lea rbx,[rbp+2048]
 mov [rbp+40],rbx
 mov qword ptr [rbp+48],-1
 mov qword ptr [rbp+56],-1
 movabs rax,MANUAL_MAGIC
 mov [rbp+3000],rax
 mov qword ptr [rbp+3008],4
 mov rax,[rsp+48]
 mov [rbp+3016],rax
 mov qword ptr [rbp+3024],1
 mov qword ptr [rbp+3032],1
 movabs rax,0x31304d5052574e54
 mov [rbx],rax
 mov qword ptr [rbx+8],1
 movabs rax,0x8000000000000000
 mov [rbx+72],rax
 mov [rbx+80],rax
 mov rax,[rsp+40]
 mov [rax],rbp
 cmp qword ptr [rbp+3016],1
 je wmc_raw_begin
 lea rdi,[rbp+1024]
 mov rsi,rsp
 mov ecx,5
 rep movsq
 lea rbx,[rbp+2304]
 mov [rbp+1064],rbx
 movabs rax,0x31304255534d5057
 mov [rbx],rax
 mov qword ptr [rbx+8],1
 mov qword ptr [rbx+16],1
 jmp wmc_typed_begin
wmc_allocation:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
 RESTORE 56
wmc_bad:
 movabs rax,ABITAG+3
 RESTORE 56
wmc_exit:
 xor eax,eax
 RESTORE 56
.size trnm_worker_private_typed_prepare_v4,.-trnm_worker_private_typed_prepare_v4

.globl trnm_worker_private_manual_acquire_v4
.type trnm_worker_private_manual_acquire_v4,@function
trnm_worker_private_manual_acquire_v4:
 SAVE 56
 call wmc_validate
 test eax,eax
 jnz wmc_bad
 cmp qword ptr [rdi+3024],2
 jne wmc_bad
 cmp qword ptr [rdi+3040],0
 jne wmc_bad
 mov rbp,rdi
 mov qword ptr [rbp+3040],1
 lea rbx,[rbp+2048]
 jmp wmc_raw_resources
.size trnm_worker_private_manual_acquire_v4,.-trnm_worker_private_manual_acquire_v4

.globl trnm_worker_private_typed_resume_v4
.type trnm_worker_private_typed_resume_v4,@function
trnm_worker_private_typed_resume_v4:
 SAVE 56
 call wmc_validate
 test eax,eax
 jnz wmc_bad
 cmp qword ptr [rdi+3016],2
 jne wmc_bad
 cmp qword ptr [rdi+3024],3
 jne wmc_bad
 cmp qword ptr [rdi+3040],0
 jne wmc_bad
 cmp qword ptr [rdi+112],0
 jne wmc_bad
 cmp qword ptr [rdi+3048],0
 jne wmc_bad
 cmp qword ptr [rdi+3064],1
 jne wmc_bad
 mov rbp,rdi
 lea rbx,[rbp+2304]
 movabs rax,0x34304b4c43535257
 mov [rbx+64],rax
 mov qword ptr [rbx+72],4
 mov qword ptr [rbx+80],1
 mov [rbx+104],rsi
 mov [rbx+112],rdx
 mov qword ptr [rbx+120],1
 mov qword ptr [rbp+3048],1
 jmp wmc_typed_record
.size trnm_worker_private_typed_resume_v4,.-trnm_worker_private_typed_resume_v4

/* The unsafe ABI accepts only the actual owned readable mapping, never an
 * arbitrary or already-unmapped pointer. Early refusal does not mutate it. */
wmc_validate:
 test rdi,rdi
 jz wmc_invalid
 test rdi,4095
 jnz wmc_invalid
 movabs rax,MANUAL_MAGIC
 cmp [rdi+3000],rax
 jne wmc_invalid
 cmp qword ptr [rdi+3008],4
 jne wmc_invalid
 cmp qword ptr [rdi+3032],1
 jne wmc_invalid
 cmp qword ptr [rdi+3056],0
 jne wmc_invalid
 lea rax,[rip+wpm_context]
 cmp [rdi],rax
 jne wmc_invalid
 mov rax,[rdi+3016]
 cmp rax,1
 jb wmc_invalid
 cmp rax,2
 ja wmc_invalid
 mov rax,[rdi+3024]
 cmp rax,1
 jb wmc_invalid
 cmp rax,5
 ja wmc_invalid
 xor eax,eax
 ret
wmc_invalid:
 mov eax,1
 ret

.globl trnm_worker_private_manual_view_v4
.type trnm_worker_private_manual_view_v4,@function
trnm_worker_private_manual_view_v4:
 SAVE 56
 call wmc_validate
 test eax,eax
 jnz wmc_bad
 test rsi,rsi
 jz wmc_bad
 mov rax,rsi
 add rax,512
 jc wmc_bad
 cmp rax,rdi
 jbe wmc_view_disjoint
 lea rdx,[rdi+4096]
 cmp rsi,rdx
 jb wmc_bad
wmc_view_disjoint:
 mov rbp,rdi
 mov rbx,rsi
 mov rdi,rsi
 xor eax,eax
 mov ecx,64
 cld
 rep stosq
 movabs rax,MANUAL_VIEW_MAGIC
 mov [rbx],rax
 mov qword ptr [rbx+8],4
 mov rax,[rbp+3024]
 mov [rbx+16],rax
 mov rax,[rbp+120]
 mov [rbx+24],rax
 mov rax,[rbp+48]
 mov [rbx+32],rax
 mov rax,[rbp+112]
 mov [rbx+40],rax
 mov [rbx+48],rbp
 mov qword ptr [rbx+56],4096
 mov rax,[rbp+3016]
 mov [rbx+64],rax
 mov rax,[rbp+3048]
 mov [rbx+72],rax
 mov rax,[rbp+3064]
 mov [rbx+80],rax
 mov rax,[rbp+1224]
 mov [rbx+88],rax
 mov rax,[rbp+3032]
 mov [rbx+96],rax
 mov rax,[rbp+3040]
 mov [rbx+104],rax
 mov rax,[rbp+3056]
 mov [rbx+112],rax
 lea rdi,[rbx+128]
 lea rsi,[rbp+2048]
 mov ecx,16
 rep movsq
 lea rsi,[rbp+2304]
 mov ecx,32
 rep movsq
 jmp wmc_exit
.size trnm_worker_private_manual_view_v4,.-trnm_worker_private_manual_view_v4

/* Valid release consumes resource rights before the first close. No return
 * permits retry. The inactive frame keeps only outer typed allocations until
 * destroy, which the Rust owner calls after its real MutexGuard destructor. */
.globl trnm_worker_private_manual_release_resources_v4
.type trnm_worker_private_manual_release_resources_v4,@function
trnm_worker_private_manual_release_resources_v4:
 SAVE 56
 call wmc_validate
 test eax,eax
 jnz wmc_bad
 test rsi,rsi
 jz wmc_bad
 mov rax,rsi
 add rax,80
 jc wmc_bad
 cmp rax,rdi
 jbe wmc_release_disjoint
 lea rdx,[rdi+4096]
 cmp rsi,rdx
 jb wmc_bad
wmc_release_disjoint:
 mov rbp,rdi
 mov r15,rsi
 mov r14,[rbp+48]
 mov r13,[rbp+56]
 xor r12d,r12d
 cmp qword ptr [rbp+112],0
 je wmc_release_no_context
 mov r12,[rbp]
wmc_release_no_context:
 mov rdx,[rbp+3024]
 mov qword ptr [rbp+3032],0
 mov qword ptr [rbp+3024],6
 mov qword ptr [rbp+3056],1
 mov qword ptr [rbp+48],-1
 mov qword ptr [rbp+56],-1
 mov qword ptr [rbp+112],0
 mov qword ptr [rbp],0
 mov rdi,r15
 xor eax,eax
 mov ecx,10
 cld
 rep stosq
 movabs rax,MANUAL_RELEASE_MAGIC
 mov [r15],rax
 mov qword ptr [r15+8],4
 mov [r15+16],rdx
 movabs rax,0x8000000000000000
 mov [r15+24],rax
 mov [r15+32],rax
 mov [r15+40],rax
 cmp r13,-1
 je wmc_release_file
 mov rdi,r13
 call wpm_file_close
 mov [r15+24],rax
wmc_release_file:
 lea rax,[rip+wpm_context]
 mov eax,dword ptr [rax+16]
 mov [r15+48],rax
 cmp r14,-1
 je wmc_release_context
 mov rdi,r14
 call wpm_file_close
 mov [r15+32],rax
 mov rdi,r14
 mov esi,1
 xor edx,edx
 mov eax,72
 syscall
 mov [r15+40],rax
wmc_release_context:
 lea rax,[rip+wpm_context]
 mov eax,dword ptr [rax+16]
 mov [r15+56],rax
 test r12,r12
 jz wmc_release_paths
 mov rdi,r12
 call wpm_context_release
wmc_release_paths:
 lea rax,[rip+wpm_context]
 mov eax,dword ptr [rax+16]
 mov [r15+64],rax
 mov rdi,[rbp+88]
 test rdi,rdi
 jz wmc_release_parent_path
 mov rsi,[rbp+96]
 mov eax,11
 syscall
 mov qword ptr [rbp+88],0
wmc_release_parent_path:
 mov rdi,[rbp+64]
 test rdi,rdi
 jz wmc_exit
 mov rsi,[rbp+104]
 mov eax,11
 syscall
 mov qword ptr [rbp+64],0
 jmp wmc_exit
.size trnm_worker_private_manual_release_resources_v4,.-trnm_worker_private_manual_release_resources_v4

.globl trnm_worker_private_manual_destroy_v4
.type trnm_worker_private_manual_destroy_v4,@function
trnm_worker_private_manual_destroy_v4:
 SAVE 56
 test rdi,rdi
 jz wmc_bad
 test rdi,4095
 jnz wmc_bad
 movabs rax,MANUAL_MAGIC
 cmp [rdi+3000],rax
 jne wmc_bad
 cmp qword ptr [rdi+3008],4
 jne wmc_bad
 cmp qword ptr [rdi+3032],0
 jne wmc_bad
 cmp qword ptr [rdi+3024],6
 jne wmc_bad
 cmp qword ptr [rdi+3056],1
 jne wmc_bad
 test rsi,rsi
 jz wmc_bad
 mov rax,rsi
 add rax,8
 jc wmc_bad
 cmp rax,rdi
 jbe wmc_destroy_disjoint
 lea rdx,[rdi+4096]
 cmp rsi,rdx
 jb wmc_bad
wmc_destroy_disjoint:
 mov rbp,rdi
 mov r15,rsi
 mov qword ptr [rbp+3056],2
 /* Native typed intermediate/outer mappings, after actual guard drop. */
 mov rdi,[rbp+1152]
 mov rsi,[rbp+1160]
 call wmc_destroy_mapping
 mov rdi,[rbp+1136]
 mov rsi,[rbp+1144]
 call wmc_destroy_mapping
 mov rdi,[rbp+1120]
 mov rsi,[rbp+1128]
 call wmc_destroy_mapping
 mov rdi,[rbp+1104]
 mov rsi,[rbp+1112]
 call wmc_destroy_mapping
 mov rdi,[rbp+1088]
 mov rsi,[rbp+1096]
 call wmc_destroy_mapping
 mov rdi,[rbp+1072]
 mov rsi,[rbp+1080]
 call wmc_destroy_mapping
 mov rdi,rbp
 mov esi,4096
 mov eax,11
 syscall
 mov [r15],rax
 test rax,rax
 js wmc_destroy_errno
 jmp wmc_exit
wmc_destroy_errno:
 neg rax
 movabs rdx,STDIOTAG
 or rax,rdx
 RESTORE 56
wmc_destroy_mapping:
 test rdi,rdi
 jz wmc_destroy_mapping_return
 mov eax,11
 syscall
wmc_destroy_mapping_return:
 ret
.size trnm_worker_private_manual_destroy_v4,.-trnm_worker_private_manual_destroy_v4

wmc_raw_begin:
 lea rdi,[rbp+160]
 xor eax,eax
 mov ecx,12
 rep stosq
 mov qword ptr [rbx+16],1
 xor eax,eax
 call wmc_raw_policy_call
 test eax,eax
 jnz wmc_raw_policy_error
 /* Path::parent Some is separate from an empty prefix. */
 mov rdi,[rbp+8]
 mov rsi,[rbp+16]
 call wpm_path_parent
 mov [rbp+72],rax
 mov [rbp+80],rcx
 test rcx,rcx
 jz wmc_raw_after_parent
 mov rsi,rax
 inc rsi
 jz wmc_raw_allocate_overflow
 test rsi,rsi
 js wmc_raw_allocate_overflow
 mov [rbp+104],rsi
 call wmc_raw_map
 cmp rax,-4095
 jae wmc_raw_alloc_errno
 mov [rbp+64],rax
 mov rdi,rax
 mov rsi,[rbp+8]
 mov rcx,[rbp+72]
 rep movsb
 mov byte ptr [rdi],0
 mov rbx,[rbp+40]
 mov qword ptr [rbx+16],2
 mov rdi,[rbp+64]
 mov rsi,[rbp+72]
 call wpm_create_dirs
 test rax,rax
 jz wmc_raw_after_parent
 movabs rdx,SEMANTICTAG+6
 cmp rax,rdx
 jne wmc_raw_failure
 movabs rax,STDIOTAG+65538
 jmp wmc_raw_failure
wmc_raw_after_parent:
 mov rbx,[rbp+40]
 mov qword ptr [rbx+16],3
 mov qword ptr [rbp+3024],2
 jmp wmc_exit
wmc_raw_resources:
 mov rdi,[rbp]
 call wpm_context_acquire
 mov qword ptr [rbp+112],1
 mov qword ptr [rbx+16],4
 /* rustix validates NUL only after directory creation and local lock. */
 mov rdi,[rbp+8]
 mov rcx,[rbp+16]
 test rcx,rcx
 jz wmc_raw_path_copy
 xor eax,eax
 repne scasb
 je wmc_raw_path_nul
wmc_raw_path_copy:
 mov rsi,[rbp+16]
 inc rsi
 jz wmc_raw_allocate_overflow
 test rsi,rsi
 js wmc_raw_allocate_overflow
 mov [rbp+96],rsi
 call wmc_raw_map
 cmp rax,-4095
 jae wmc_raw_alloc_errno
 mov [rbp+88],rax
 mov rdi,rax
 mov rsi,[rbp+8]
 mov rcx,[rbp+16]
 rep movsb
 mov byte ptr [rdi],0
 mov edi,-100
 mov rsi,[rbp+88]
 /* Pinned rustix 1.1.6 linux_raw::openat also sets O_LARGEFILE (0x8000). */
 mov edx,0xa8442
 mov r10d,384
 mov eax,257
 syscall
 test rax,rax
 js wmc_raw_rustix_errno
 mov [rbp+48],rax
 mov qword ptr [rbx+16],5
 mov rdi,rax
 mov esi,2
 mov eax,73
 syscall
 test rax,rax
 js wmc_raw_rustix_errno
 mov qword ptr [rbx+16],6
 mov rdi,[rbp+48]
 lea rsi,[rip+wmc_raw_empty]
 mov edx,0x1000
 lea rcx,[rbp+256]
 call wpm_file_metadata
 test rax,rax
 js wmc_raw_std_errno
 /* Marshal actual normalized metadata into the pure HIA state. */
 mov eax,107
 syscall
 mov [rbp+168],rax
 mov eax,dword ptr [rbp+280]
 mov [rbp+176],rax
 mov rax,[rbp+272]
 mov [rbp+184],rax
 mov eax,dword ptr [rbp+284]
 mov [rbp+192],rax
 mov rax,[rbp+304]
 mov [rbp+200],rax
 mov [rbx+40],rax
 mov rax,[rbp+256]
 mov [rbp+208],rax
 mov [rbx+56],rax
 mov rax,[rbp+264]
 mov [rbp+216],rax
 mov [rbx+64],rax
 mov qword ptr [rbx+16],7
 mov eax,1
 call wmc_raw_policy_call
 test eax,eax
 jnz wmc_raw_policy_error
 mov qword ptr [rbx+16],8
 mov eax,2
 call wmc_raw_policy_call
 cmp eax,256
 je wmc_raw_tail_required
 test eax,eax
 jnz wmc_raw_policy_error
 jmp wmc_raw_seek_end
wmc_raw_tail_required:
 mov qword ptr [rbx+16],9
 mov rdi,[rbp+48]
 mov rsi,-1
 mov edx,2
 mov eax,8
 syscall
 test rax,rax
 js wmc_raw_std_errno
 mov qword ptr [rbx+16],10
wmc_raw_tail_read:
 mov rdi,[rbp+48]
 lea rsi,[rbp+136]
 mov edx,1
 xor eax,eax
 syscall
 cmp rax,-4
 je wmc_raw_tail_read
 test rax,rax
 js wmc_raw_std_errno
 jz wmc_raw_read_eof
 movzx eax,byte ptr [rbp+136]
 mov [rbp+240],rax
 mov qword ptr [rbx+16],11
 mov eax,3
 call wmc_raw_policy_call
 test eax,eax
 jnz wmc_raw_policy_error
wmc_raw_seek_end:
 mov qword ptr [rbx+16],12
 mov rdi,[rbp+48]
 xor esi,esi
 mov edx,2
 mov eax,8
 syscall
 test rax,rax
 js wmc_raw_std_errno
 mov qword ptr [rbx+16],13
 mov r12,[rbp+24]
 mov r13,[rbp+32]
wmc_raw_write_line:
 test r13,r13
 jz wmc_raw_write_newline
 mov rdi,[rbp+48]
 mov rsi,r12
 mov rdx,r13
 mov eax,1
 syscall
 cmp rax,-4
 je wmc_raw_write_line
 test rax,rax
 js wmc_raw_std_errno
 jz wmc_raw_write_zero
 add r12,rax
 sub r13,rax
 add [rbx+48],rax
 jmp wmc_raw_write_line
wmc_raw_write_newline:
 mov qword ptr [rbx+16],14
wmc_raw_write_newline_retry:
 mov rdi,[rbp+48]
 lea rsi,[rip+wmc_raw_lf]
 mov edx,1
 mov eax,1
 syscall
 cmp rax,-4
 je wmc_raw_write_newline_retry
 test rax,rax
 js wmc_raw_std_errno
 jz wmc_raw_write_zero
 add [rbx+48],rax
 mov qword ptr [rbx+16],15
wmc_raw_sync_file:
 mov rdi,[rbp+48]
 mov eax,74
 syscall
 cmp rax,-4
 je wmc_raw_sync_file
 test rax,rax
 js wmc_raw_std_errno
 mov qword ptr [rbx+96],1
 mov qword ptr [rbx+16],16
 mov edi,-100
 mov rsi,[rbp+88]
 mov edx,0x100
 lea rcx,[rbp+400]
 call wpm_file_metadata
 test rax,rax
 js wmc_raw_std_errno
 mov rax,[rbp+400]
 mov [rbp+224],rax
 mov rax,[rbp+408]
 mov [rbp+232],rax
 mov qword ptr [rbx+16],17
 mov eax,4
 call wmc_raw_policy_call
 test eax,eax
 jnz wmc_raw_policy_error
 cmp qword ptr [rbp+80],0
 je wmc_raw_success
 mov qword ptr [rbx+16],18
wmc_raw_parent_open:
 mov edi,-100
 mov rsi,[rbp+64]
 mov edx,0x80000
 xor r10d,r10d
 mov eax,257
 syscall
 cmp rax,-4
 je wmc_raw_parent_open
 test rax,rax
 js wmc_raw_std_errno
 mov [rbp+56],rax
 mov qword ptr [rbx+16],19
wmc_raw_parent_sync:
 mov rdi,[rbp+56]
 mov eax,74
 syscall
 cmp rax,-4
 je wmc_raw_parent_sync
 test rax,rax
 js wmc_raw_std_errno
 mov qword ptr [rbx+104],1
 mov rdi,[rbp+56]
 call wpm_file_close
 mov [rbx+80],rax
 mov qword ptr [rbp+56],-1
wmc_raw_success:
 mov qword ptr [rbx+16],20
 mov qword ptr [rbp+3024],5
 cmp qword ptr [rbp+3016],2
 jne wmc_exit
 mov qword ptr [rbp+2320],7
 jmp wmc_exit
wmc_raw_policy_error:
 cmp eax,101
 je wmc_raw_bad_line_abi
 movabs rdx,SEMANTICTAG
 or rax,rdx
 jmp wmc_raw_failure
wmc_raw_bad_line_abi:
 movabs rax,ABITAG+2
 jmp wmc_raw_failure
wmc_raw_bad_context:
 movabs rax,ABITAG+1
 jmp wmc_raw_failure
wmc_raw_path_nul:
 mov rax,-22
wmc_raw_rustix_errno:
 neg rax
 movabs rdx,RUSTIXTAG
 or rax,rdx
 jmp wmc_raw_failure
wmc_raw_std_errno:
 neg rax
 movabs rdx,STDIOTAG
 or rax,rdx
 jmp wmc_raw_failure
wmc_raw_read_eof:
 movabs rax,STDIOTAG+65537
 jmp wmc_raw_failure
wmc_raw_write_zero:
 movabs rax,STDIOTAG+65536
 jmp wmc_raw_failure
wmc_raw_allocate_overflow:
 mov rax,-12
wmc_raw_alloc_errno:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
wmc_raw_failure:
 mov [rbp+120],rax
 mov rbx,[rbp+40]
 mov edx,eax
 mov [rbx+32],rdx
 shr rax,32
 mov [rbx+24],rax
 mov rax,[rbp+120]
 mov [rbp+2328],rax
 mov qword ptr [rbp+3024],1
 cmp qword ptr [rbp+3040],0
 je wmc_exit
 mov qword ptr [rbp+3024],4
 jmp wmc_exit

wmc_raw_policy_call:
 mov [rbp+160],rax
 mov rdi,[rbp+24]
 mov rsi,[rbp+32]
 lea rdx,[rbp+544]
 mov ecx,32
 lea r8,[rbp+160]
 mov r9d,96
 sub rsp,8
 call wpm_policy_hia
 add rsp,8
 ret
wmc_raw_map:
 xor edi,edi
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 ret


wmc_typed_begin:
 mov rsi,[rbp+1056]
 add rsi,72
 jc wmc_typed_allocation_overflow
 test rsi,rsi
 js wmc_typed_allocation_overflow
 mov [rbp+1080],rsi
 call wmc_typed_map
 cmp rax,-4095
 jae wmc_typed_allocation_errno
 mov [rbp+1072],rax
 mov rdi,[rbp+1048]
 mov rsi,[rbp+1056]
 mov rdx,rax
 mov rcx,[rbp+1080]
 lea r8,[rbp+1232]
 mov r9d,128
 call wms_prepare_hia
 mov [rbx+56],rax
 test rax,rax
 jz wmc_typed_prepared
 cmp rax,100
 je wmc_typed_bad_frame
 jmp wmc_typed_invariant
wmc_typed_prepared:
 mov rdx,[rbp+1072]
 movabs rax,0x31304c50544d5057
 cmp [rdx],rax
 jne wmc_typed_invariant
 mov rax,[rdx+8]
 mov rcx,[rdx+16]
 cmp rax,48
 jb wmc_typed_invariant
 cmp rcx,48
 jb wmc_typed_invariant
 mov [rbp+1184],rax
 mov [rbp+1200],rcx
 add rcx,rax
 jc wmc_typed_invariant
 add rcx,24
 jc wmc_typed_invariant
 cmp rcx,[rbp+1080]
 jne wmc_typed_invariant
 lea rdx,[rdx+24]
 mov [rbp+1176],rdx
 add rdx,rax
 jc wmc_typed_invariant
 mov [rbp+1192],rdx
 mov qword ptr [rbx+16],2
 /* Conservative checked capacities, without a semantic string length cap. */
 mov rax,[rbp+1184]
 mov ecx,4
 mul rcx
 test rdx,rdx
 jnz wmc_typed_allocation_overflow
 add rax,256
 jc wmc_typed_allocation_overflow
 test rax,rax
 js wmc_typed_allocation_overflow
 mov [rbp+1096],rax
 mov rsi,rax
 call wmc_typed_map
 cmp rax,-4095
 jae wmc_typed_allocation_errno
 mov [rbp+1088],rax
 mov rdi,[rbp+1176]
 mov rsi,[rbp+1184]
 mov rdx,rax
 mov rcx,[rbp+1096]
 lea r8,[rbp+1232]
 mov r9d,128
 call wms_template_hia
 mov [rbx+56],rax
 test rax,rax
 jnz wmc_typed_invariant
 mov rdx,[rbp+1088]
 mov rax,[rdx]
 mov rcx,[rbp+1096]
 sub rcx,8
 cmp rax,rcx
 ja wmc_typed_invariant
 mov [rbp+1208],rax
 mov [rbx+32],rax
 mov rax,[rbp+1200]
 mov ecx,4
 mul rcx
 test rdx,rdx
 jnz wmc_typed_allocation_overflow
 add rax,256
 jc wmc_typed_allocation_overflow
 test rax,rax
 js wmc_typed_allocation_overflow
 mov [rbp+1112],rax
 mov rsi,rax
 call wmc_typed_map
 cmp rax,-4095
 jae wmc_typed_allocation_errno
 mov [rbp+1104],rax
 mov rdi,[rbp+1192]
 mov rsi,[rbp+1200]
 mov rdx,rax
 mov rcx,[rbp+1112]
 lea r8,[rbp+1232]
 mov r9d,128
 call wms_template_hia
 mov [rbx+56],rax
 test rax,rax
 jnz wmc_typed_invariant
 mov rdx,[rbp+1104]
 mov rax,[rdx]
 mov rcx,[rbp+1112]
 sub rcx,8
 cmp rax,rcx
 ja wmc_typed_invariant
 mov [rbp+1216],rax
 mov [rbx+40],rax
 /* The unchanged original now_ms call follows BOTH complete templates. */
 mov qword ptr [rbx+16],3
 mov qword ptr [rbp+3024],3
 mov qword ptr [rbp+3064],1
 jmp wmc_exit
wmc_typed_record:
 mov qword ptr [rbx+16],4
 mov rsi,[rbp+1056]
 add rsi,32
 jc wmc_typed_allocation_overflow
 add rsi,[rbp+1208]
 jc wmc_typed_allocation_overflow
 add rsi,[rbp+1216]
 jc wmc_typed_allocation_overflow
 test rsi,rsi
 js wmc_typed_allocation_overflow
 mov [rbp+1128],rsi
 call wmc_typed_map
 cmp rax,-4095
 jae wmc_typed_allocation_errno
 mov [rbp+1120],rax
 mov rdi,rax
 movabs rax,0x31304345524d5057
 mov [rdi],rax
 mov rsi,[rbp+1048]
 mov rax,[rsi+8]
 mov [rdi+8],rax
 mov rax,[rbx+104]
 mov [rdi+16],rax
 mov rax,[rbx+112]
 mov [rdi+24],rax
 mov rax,[rsi+16]
 mov [rdi+32],rax
 mov rax,[rsi+24]
 mov [rdi+40],rax
 mov rax,[rsi+32]
 mov [rdi+48],rax
 mov rax,[rsi+40]
 mov [rdi+56],rax
 mov rax,[rbp+1208]
 mov [rdi+64],rax
 mov rax,[rbp+1216]
 mov [rdi+72],rax
 add rdi,80
 add rsi,48
 mov rcx,[rbp+1056]
 sub rcx,48
 rep movsb
 mov rsi,[rbp+1088]
 add rsi,8
 mov rcx,[rbp+1208]
 rep movsb
 mov rsi,[rbp+1104]
 add rsi,8
 mov rcx,[rbp+1216]
 rep movsb
 mov rsi,[rbp+1128]
 add rsi,176
 jc wmc_typed_allocation_overflow
 test rsi,rsi
 js wmc_typed_allocation_overflow
 mov [rbp+1144],rsi
 call wmc_typed_map
 cmp rax,-4095
 jae wmc_typed_allocation_errno
 mov [rbp+1136],rax
 mov rdi,[rbp+1120]
 mov rsi,[rbp+1128]
 mov rdx,rax
 mov rcx,[rbp+1144]
 lea r8,[rbp+1232]
 mov r9d,128
 call wms_record_hia
 mov [rbx+56],rax
 test rax,rax
 jnz wmc_typed_invariant
 mov rdx,[rbp+1136]
 movabs rax,0x313052474f4c4a57
 cmp [rdx],rax
 jne wmc_typed_invariant
 mov rax,[rbp+1144]
 cmp [rdx+8],rax
 jne wmc_typed_invariant
 mov qword ptr [rbx+16],5
 mov ecx,6
 mul rcx
 test rdx,rdx
 jnz wmc_typed_allocation_overflow
 add rax,1024
 jc wmc_typed_allocation_overflow
 test rax,rax
 js wmc_typed_allocation_overflow
 mov [rbp+1160],rax
 mov rsi,rax
 call wmc_typed_map
 cmp rax,-4095
 jae wmc_typed_allocation_errno
 mov [rbp+1152],rax
 mov rdi,[rbp+1136]
 mov rsi,[rbp+1144]
 mov rdx,rax
 mov rcx,[rbp+1160]
 lea r8,[rbp+1232]
 mov r9d,128
 call wms_encode_hia
 mov [rbx+56],rax
 test rax,rax
 jnz wmc_typed_invariant
 mov rdx,[rbp+1152]
 movabs rax,0x31304a474f4c4a57
 cmp [rdx],rax
 jne wmc_typed_invariant
 mov rax,[rdx+8]
 mov rcx,[rbp+1160]
 sub rcx,16
 cmp rax,rcx
 ja wmc_typed_invariant
 mov [rbp+1224],rax
 mov [rbx+48],rax
 mov qword ptr [rbx+16],6
 mov rax,[rbp+1152]
 add rax,16
 mov [rbp+24],rax
 mov rax,[rbp+1224]
 mov [rbp+32],rax
 lea rbx,[rbp+2048]
 jmp wmc_raw_begin
wmc_typed_bad_context:
 movabs rax,ABITAG+1
 jmp wmc_typed_failure
wmc_typed_bad_frame:
 movabs rax,ABITAG+2
 jmp wmc_typed_failure
wmc_typed_allocation_overflow:
 movabs rax,ALLOCTAG+12
 jmp wmc_typed_failure
wmc_typed_allocation_errno:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
 jmp wmc_typed_failure
wmc_typed_invariant:
 movabs rax,INVARIANTTAG+1
wmc_typed_failure:
 mov [rbp+1168],rax
 mov [rbx+24],rax
 mov [rbp+120],rax
 mov qword ptr [rbp+3024],1
 jmp wmc_exit

wmc_typed_map:
 xor edi,edi
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 ret
.size wmc_typed_map,.-wmc_typed_map
.section .rodata
wmc_raw_empty: .byte 0
wmc_raw_lf: .byte 10
.section .note.GNU-stack,"",@progbits
