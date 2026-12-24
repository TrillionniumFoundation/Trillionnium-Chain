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
