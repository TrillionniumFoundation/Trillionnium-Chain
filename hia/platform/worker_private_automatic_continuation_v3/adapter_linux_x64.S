/* Complete active journal_automatic_submission platform composition.
 * Business admission/replay/hash/clock conversion/serialization and capacity
 * execute genuine separately bound HIA. This reviewed ISA owns the OS calls,
 * request representation, synchronization, allocation and cleanup lifetimes.
 * Link exactly one frozen manual owner image: its singleton and statx cache
 * are shared by both public operations. No independent lock/image is defined.
 */
.intel_syntax noprefix
.set STDIOTAG,0x100000000
.set RUSTIXTAG,0x200000000
.set SEMANTICTAG,0x300000000
.set ABITAG,0x400000000
.set ALLOCTAG,0x500000000
.set INVARIANTTAG,0x700000000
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
.hidden wpm_context,wpm_context_acquire,wpm_context_release
.hidden wpm_file_metadata,wpm_file_close,wpm_create_dirs,wpm_path_parent
.hidden wpm_policy_hia,wpa_policy_hia,wpav2_replay_hia,wpa_commitment_hia,wpa_record_hia
.hidden trnm_worker_now_ms_v1
/* Versioned Linux ABI/resource control; business decisions stay in HIA.
 * The 4096-byte owned frame retains all platform locals across Rust calls.
 * Old logical locals occupy [0,2232), result [2304,2624), control [2624,2664).
 * No caller stack pointer, clock callback or Rust unwind crosses this ABI.
 */
.set CONT_MAGIC,0x33304b5443415057
.set VIEW_MAGIC,0x3330575643415057
.set RESULT_MAGIC,0x3330435455415057
.set RELEASE_MAGIC,0x3330524350415057
.section .text
.globl trnm_worker_private_automatic_prepare_v3
.type trnm_worker_private_automatic_prepare_v3,@function
trnm_worker_private_automatic_prepare_v3:
 SAVE 56
 mov [rsp],rdi
 mov [rsp+8],rsi
 mov [rsp+16],rdx
 mov [rsp+24],rcx
 mov [rsp+32],r8
 mov [rsp+40],r9
 lea rax,[rip+wpm_context]
 cmp rdi,rax
 jne continuation_bad
 test r9,r9
 jz continuation_bad
 test r9,7
 jnz continuation_bad
 test rsi,rsi
 jz continuation_bad
 test rcx,rcx
 jz continuation_bad
 mov esi,4096
 call wpa_map
 cmp rax,-4095
 jae continuation_allocation
 mov rbp,rax
 mov rdi,rax
 mov rsi,rsp
 mov ecx,5
 cld
 rep movsq
 lea rbx,[rbp+2304]
 mov [rbp+40],rbx
 mov qword ptr [rbp+48],-1
 mov qword ptr [rbp+56],-1
 movabs rax,CONT_MAGIC
 mov [rbp+2624],rax
 mov qword ptr [rbp+2632],3
 mov qword ptr [rbp+2640],1
 mov qword ptr [rbp+2648],1
 movabs rax,RESULT_MAGIC
 mov [rbx],rax
 mov qword ptr [rbx+8],3
 movabs rax,0x8000000000000000
 mov [rbx+80],rax
 mov [rbx+88],rax
 mov rax,[rsp+40]
 mov [rax],rbp
 jmp wpa_begin_admission
continuation_allocation:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
 RESTORE 56
continuation_bad:
 movabs rax,ABITAG+3
 RESTORE 56
.size trnm_worker_private_automatic_prepare_v3,.-trnm_worker_private_automatic_prepare_v3

/* Only the safe Rust owner calls this after acquiring its actual MutexGuard.
 * Open/flock/metadata failures return with the context and optional File held.
 */
.globl trnm_worker_private_automatic_acquire_v3
.type trnm_worker_private_automatic_acquire_v3,@function
trnm_worker_private_automatic_acquire_v3:
 SAVE 56
 call continuation_validate
 test eax,eax
 jnz continuation_bad
 cmp qword ptr [rdi+2640],2
 jne continuation_bad
 cmp qword ptr [rdi+2656],0
 jne continuation_bad
 mov rbp,rdi
 lea rbx,[rbp+2304]
 mov qword ptr [rbp+2656],1
 jmp wpa_continue_resources
.size trnm_worker_private_automatic_acquire_v3,.-trnm_worker_private_automatic_acquire_v3

.globl trnm_worker_private_automatic_resume_v3
.type trnm_worker_private_automatic_resume_v3,@function
trnm_worker_private_automatic_resume_v3:
 SAVE 56
 call continuation_validate
 test eax,eax
 jnz continuation_bad
 cmp qword ptr [rdi+2640],3
 jne continuation_bad
 cmp qword ptr [rdi+2656],1
 jne continuation_bad
 cmp qword ptr [rdi+112],1
 jne continuation_bad
 cmp qword ptr [rdi+2552],0
 jne continuation_bad
 mov rbp,rdi
 lea rbx,[rbp+2304]
 /* Explicit Rust sample representation; no fabricated POSIX sec/nsec. */
 movabs rax,0x33304b4c43535257
 mov [rbx+192],rax
 mov qword ptr [rbx+200],3
 mov qword ptr [rbx+208],1
 mov [rbx+232],rsi
 mov [rbx+240],rdx
 mov qword ptr [rbx+248],1
 jmp wpa_continue_record
.size trnm_worker_private_automatic_resume_v3,.-trnm_worker_private_automatic_resume_v3

/* Internal live-token validation. The caller provides an owned readable token;
 * probing arbitrary/unmapped pointers is outside this unsafe C contract. */
continuation_validate:
 test rdi,rdi
 jz continuation_invalid
 test rdi,4095
 jnz continuation_invalid
 movabs rax,CONT_MAGIC
 cmp [rdi+2624],rax
 jne continuation_invalid
 cmp qword ptr [rdi+2632],3
 jne continuation_invalid
 cmp qword ptr [rdi+2648],1
 jne continuation_invalid
 lea rax,[rip+wpm_context]
 cmp [rdi],rax
 jne continuation_invalid
 mov rax,[rdi+2640]
 cmp rax,1
 jb continuation_invalid
 cmp rax,5
 ja continuation_invalid
 xor eax,eax
 ret
continuation_invalid:
 mov eax,1
 ret

/* A view is a read-only description of live mappings, never an owning result.
 * Its pointers are borrowed only until the next acquire/resume/release call.
 */
.globl trnm_worker_private_automatic_view_v3
.type trnm_worker_private_automatic_view_v3,@function
trnm_worker_private_automatic_view_v3:
 SAVE 56
 call continuation_validate
 test eax,eax
 jnz continuation_bad
 test rsi,rsi
 jz continuation_bad
 mov rax,rsi
 add rax,512
 jc continuation_bad
 cmp rax,rdi
 jbe continuation_view_disjoint
 lea rdx,[rdi+4096]
 cmp rsi,rdx
 jb continuation_bad
continuation_view_disjoint:
 mov rbp,rdi
 mov rbx,rsi
 mov rdi,rsi
 xor eax,eax
 mov ecx,64
 cld
 rep stosq
 movabs rax,VIEW_MAGIC
 mov [rbx],rax
 mov qword ptr [rbx+8],3
 mov rax,[rbp+2640]
 mov [rbx+16],rax
 mov rax,[rbp+120]
 mov [rbx+24],rax
 mov rax,[rbp+48]
 mov [rbx+32],rax
 mov rax,[rbp+112]
 mov [rbx+40],rax
 mov [rbx+48],rbp
 mov qword ptr [rbx+56],4096
 mov rax,[rbp+128]
 test rax,rax
 jz continuation_view_no_history
 add rax,[rbp+32]
 mov [rbx+64],rax
 mov rax,[rbp+144]
 mov [rbx+72],rax
continuation_view_no_history:
 cmp qword ptr [rbp+2328],3
 jne continuation_view_no_diagnostic
 cmp qword ptr [rbp+2336],9
 jne continuation_view_no_diagnostic
 mov rax,[rbp+904]
 mov [rbx+80],rax
 mov rax,[rbp+2600]
 mov [rbx+88],rax
 mov rax,[rbp+912]
 mov [rbx+96],rax
continuation_view_no_diagnostic:
 mov rax,[rbp+2648]
 mov [rbx+104],rax
 mov rax,[rbp+2552]
 mov [rbx+112],rax
 lea rdi,[rbx+128]
 lea rsi,[rbp+2304]
 mov ecx,40
 rep movsq
 lea rsi,[rbp+720]
 mov ecx,8
 rep movsq
 xor eax,eax
 RESTORE 56
.size trnm_worker_private_automatic_view_v3,.-trnm_worker_private_automatic_view_v3

/* Every valid release consumes the frame before its first cleanup operation.
 * Even an eventual munmap error leaves an inactive mapping: retry is forbidden.
 * Invalid-ABI returns occur before writes or resource operations.
 */
.globl trnm_worker_private_automatic_release_v3
.type trnm_worker_private_automatic_release_v3,@function
trnm_worker_private_automatic_release_v3:
 SAVE 56
 call continuation_validate
 test eax,eax
 jnz continuation_bad
 test rsi,rsi
 jz continuation_bad
 mov rax,rsi
 add rax,80
 jc continuation_bad
 cmp rax,rdi
 jbe continuation_release_disjoint
 lea rdx,[rdi+4096]
 cmp rsi,rdx
 jb continuation_bad
continuation_release_disjoint:
 mov rbp,rdi
 mov r15,rsi
 lea rbx,[rbp+2304]
 mov r14,[rbp+48]
 mov r13,[rbp+56]
 xor r12d,r12d
 cmp qword ptr [rbp+112],0
 je continuation_no_context
 mov r12,[rbp]
continuation_no_context:
 mov rdx,[rbp+2640]
 mov qword ptr [rbp+2648],0
 mov qword ptr [rbp+2640],6
 mov qword ptr [rbp+48],-1
 mov qword ptr [rbp+56],-1
 mov qword ptr [rbp+112],0
 mov qword ptr [rbp],0
 mov rdi,r15
 xor eax,eax
 mov ecx,10
 cld
 rep stosq
 movabs rax,RELEASE_MAGIC
 mov [r15],rax
 mov qword ptr [r15+8],3
 mov [r15+16],rdx
 movabs rax,0x8000000000000000
 mov [r15+24],rax
 mov [r15+32],rax
 mov [r15+40],rax
 cmp r13,-1
 je continuation_free_record
 mov rdi,r13
 call wpm_file_close
 mov [r15+24],rax
continuation_free_record:
 cmp qword ptr [rbp+816],0
 je continuation_free_record_request
 mov rdi,[rbp+816]
 mov rsi,[rbp+824]
 mov eax,11
 syscall
continuation_free_record_request:
 cmp qword ptr [rbp+800],0
 je continuation_free_commitment
 mov rdi,[rbp+800]
 mov rsi,[rbp+808]
 mov eax,11
 syscall
continuation_free_commitment:
 cmp qword ptr [rbp+784],0
 je continuation_free_diagnostic
 mov rdi,[rbp+784]
 mov rsi,[rbp+792]
 mov eax,11
 syscall
continuation_free_diagnostic:
 cmp qword ptr [rbp+904],0
 je continuation_free_history
 mov rdi,[rbp+904]
 mov rsi,[rbp+912]
 mov eax,11
 syscall
continuation_free_history:
 cmp qword ptr [rbp+128],0
 je continuation_close_file
 mov rdi,[rbp+128]
 mov rsi,[rbp+136]
 mov eax,11
 syscall
continuation_close_file:
 lea rax,[rip+wpm_context]
 mov eax,dword ptr [rax+16]
 mov [r15+48],rax
 cmp r14,-1
 je continuation_release_context
 mov rdi,r14
 call wpm_file_close
 mov [r15+32],rax
 mov rdi,r14
 mov esi,1
 xor edx,edx
 mov eax,72
 syscall
 mov [r15+40],rax
continuation_release_context:
 lea rax,[rip+wpm_context]
 mov eax,dword ptr [rax+16]
 mov [r15+56],rax
 test r12,r12
 jz continuation_free_path
 mov rdi,r12
 call wpm_context_release
continuation_free_path:
 lea rax,[rip+wpm_context]
 mov eax,dword ptr [rax+16]
 mov [r15+64],rax
 cmp qword ptr [rbp+88],0
 je continuation_free_parent
 mov rdi,[rbp+88]
 mov rsi,[rbp+96]
 mov eax,11
 syscall
continuation_free_parent:
 cmp qword ptr [rbp+64],0
 je continuation_release_frame
 mov rdi,[rbp+64]
 mov rsi,[rbp+104]
 mov eax,11
 syscall
continuation_release_frame:
 mov rdi,rbp
 mov esi,4096
 mov eax,11
 syscall
 mov [r15+72],rax
 test rax,rax
 js continuation_release_errno
 xor eax,eax
 RESTORE 56
continuation_release_errno:
 neg rax
 movabs rdx,STDIOTAG
 or rax,rdx
 RESTORE 56
.size trnm_worker_private_automatic_release_v3,.-trnm_worker_private_automatic_release_v3

.type wpa_begin_admission,@function
wpa_begin_admission:
 lea rdi,[rbp+160]
 xor eax,eax
 mov ecx,12
 rep stosq
 mov qword ptr [rbx+16],1
 /* The public arguments use the replay frame with an explicitly empty
  * history. HIA proves that field before the complete replay admission. */
 xor eax,eax
 call wpa_policy_call
 test rax,rax
 jnz wpa_bad_frame
 mov rdi,[rbp+24]
 mov rsi,[rbp+32]
 lea rdx,[rbp+576]
 mov ecx,320
 lea r8,[rbp+960]
 mov r9d,1229
 call wpav2_replay_hia
 test rax,rax
 jnz wpa_replay_error
 movabs rax,0x3230304450524157
 cmp [rbp+576],rax
 jne wpa_invariant
 cmp qword ptr [rbp+584],0
 jne wpa_invariant
 /* Path::parent preserves its independent Some flag, including Some(""). */
 mov rdi,[rbp+8]
 mov rsi,[rbp+16]
 call wpm_path_parent
 mov [rbp+72],rax
 mov [rbp+80],rcx
 test rcx,rcx
 jz wpa_after_parent
 mov rsi,rax
 inc rsi
 jz wpa_allocate_overflow
 test rsi,rsi
 js wpa_allocate_overflow
 mov [rbp+104],rsi
 call wpa_map
 cmp rax,-4095
 jae wpa_alloc_errno
 mov [rbp+64],rax
 mov rdi,rax
 mov rsi,[rbp+8]
 mov rcx,[rbp+72]
 rep movsb
 mov byte ptr [rdi],0
 mov qword ptr [rbx+16],2
 mov rdi,[rbp+64]
 mov rsi,[rbp+72]
 call wpm_create_dirs
 test rax,rax
 jz wpa_after_parent
 movabs rdx,SEMANTICTAG+6
 cmp rax,rdx
 jne wpa_failure
 movabs rax,STDIOTAG+65538
 jmp wpa_failure
wpa_after_parent:
 mov qword ptr [rbx+16],3
 mov qword ptr [rbp+2640],2
 jmp wpa_exit
wpa_continue_resources:
 mov rdi,[rbp]
 call wpm_context_acquire
 mov qword ptr [rbp+112],1
 mov qword ptr [rbx+16],4
 /* Exact rustix NUL check follows mkdir and the shared process mutex. */
 mov rdi,[rbp+8]
 mov rcx,[rbp+16]
 test rcx,rcx
 jz wpa_path_copy
 xor eax,eax
 repne scasb
 je wpa_path_nul
wpa_path_copy:
 mov rsi,[rbp+16]
 inc rsi
 jz wpa_allocate_overflow
 test rsi,rsi
 js wpa_allocate_overflow
 mov [rbp+96],rsi
 call wpa_map
 cmp rax,-4095
 jae wpa_alloc_errno
 mov [rbp+88],rax
 mov rdi,rax
 mov rsi,[rbp+8]
 mov rcx,[rbp+16]
 rep movsb
 mov byte ptr [rdi],0
 mov edi,-100
 mov rsi,[rbp+88]
 /* Source OFlags plus pinned rustix1.1.6's O_LARGEFILE. */
 mov edx,0xa8442
 mov r10d,384
 mov eax,257
 syscall
 test rax,rax
 js wpa_rustix_errno
 mov [rbp+48],rax
 mov qword ptr [rbx+16],5
 mov rdi,rax
 mov esi,2
 mov eax,73
 syscall
 test rax,rax
 js wpa_rustix_errno
 mov qword ptr [rbx+16],6
 mov rdi,[rbp+48]
 lea rsi,[rip+wpa_empty]
 mov edx,0x1000
 lea rcx,[rbp+256]
 call wpm_file_metadata
 test rax,rax
 js wpa_std_errno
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
 mov [rbx+64],rax
 mov rax,[rbp+264]
 mov [rbp+216],rax
 mov [rbx+72],rax
 mov qword ptr [rbx+16],7
 mov eax,1
 call wpa_manual_policy_call
 test rax,rax
 jz wpa_initial_capacity
 cmp rax,2
 jne wpa_invariant_status
 movabs rax,SEMANTICTAG+4
 jmp wpa_failure
wpa_initial_capacity:
 mov qword ptr [rbx+16],8
 mov eax,1
 call wpa_policy_call
 test rax,rax
 jz wpa_seek_start
 cmp rax,4
 jne wpa_invariant_status
 jmp wpa_capacity
wpa_seek_start:
 mov qword ptr [rbx+16],9
 mov rdi,[rbp+48]
 xor esi,esi
 xor edx,edx
 mov eax,8
 syscall
 test rax,rax
 js wpa_std_errno
 /* The original reads through Take(MAX_LOG_BYTES+1), independent of the
  * original metadata length. Reserve that virtual extent; no row-count cap. */
 mov rsi,[rbp+32]
 add rsi,67108865
 jc wpa_allocate_overflow
 test rsi,rsi
 js wpa_allocate_overflow
 mov [rbp+136],rsi
 call wpa_map
 cmp rax,-4095
 jae wpa_alloc_errno
 mov [rbp+128],rax
 mov rdi,rax
 mov rsi,[rbp+24]
 mov rcx,[rbp+32]
 rep movsb
 mov qword ptr [rbx+16],10
wpa_read_history:
 mov rdx,67108865
 sub rdx,[rbp+144]
 jz wpa_replay
 mov rdi,[rbp+48]
 mov rsi,[rbp+128]
 add rsi,[rbp+32]
 add rsi,[rbp+144]
 xor eax,eax
 syscall
 cmp rax,-4
 je wpa_read_history
 test rax,rax
 js wpa_std_errno
 jz wpa_replay
 add [rbp+144],rax
 mov rcx,[rbp+144]
 mov [rbx+48],rcx
 jmp wpa_read_history
wpa_replay:
 mov qword ptr [rbx+16],11
 /* One owned result captures the first failing decode in this invocation.
  * Its lifetime is independent of the history mapping and filesystem path. */
 mov rsi,[rbp+144]
 add rsi,320
 jc wpa_allocate_overflow
 mov [rbp+912],rsi
 call wpa_map
 cmp rax,-4095
 jae wpa_alloc_errno
 mov [rbp+904],rax
 mov rdi,[rbp+128]
 mov rax,[rbp+144]
 mov [rdi+40],rax
 mov rsi,[rbp+32]
 add rsi,rax
 mov rdx,[rbp+904]
 mov rcx,[rbp+912]
 lea r8,[rbp+960]
 mov r9d,1229
 call wpav2_replay_hia
 test rax,rax
 jnz wpa_replay_error
 mov rsi,[rbp+904]
 lea rdi,[rbp+576]
 mov ecx,10
 rep movsq
 movabs rax,0x3230304450524157
 cmp [rbp+576],rax
 jne wpa_invariant
 cmp qword ptr [rbp+584],0
 je wpa_new_record
 cmp qword ptr [rbp+584],1
 jne wpa_invariant
 mov qword ptr [rbx+120],1
 lea rsi,[rbp+592]
 lea rdi,[rbp+840]
 mov ecx,8
 rep movsq
 mov qword ptr [rbx+16],12
 mov edi,-100
 mov rsi,[rbp+88]
 mov edx,0x100
 lea rcx,[rbp+400]
 call wpm_file_metadata
 test rax,rax
 js wpa_std_errno
 mov rax,[rbp+400]
 mov [rbp+224],rax
 mov rax,[rbp+408]
 mov [rbp+232],rax
 mov qword ptr [rbx+16],13
 mov eax,4
 call wpa_manual_policy_call
 test rax,rax
 jz wpa_success
 cmp rax,6
 jne wpa_invariant_status
 movabs rax,SEMANTICTAG+13
 jmp wpa_failure
wpa_new_record:
 mov qword ptr [rbx+120],2
 mov qword ptr [rbx+16],14
 /* Exact WCMTH001 transport: result,salt,worker. Actual HIA commitment
  * completes BEFORE the original's first now_ms() evaluation. */
 mov rsi,[rbp+32]
 sub rsi,8
 mov [rbp+792],rsi
 call wpa_map
 cmp rax,-4095
 jae wpa_alloc_errno
 mov [rbp+784],rax
 movabs rdx,0x31303048544d4357
 mov [rax],rdx
 mov rsi,[rbp+24]
 mov rdx,[rsi+8]
 mov [rax+8],rdx
 mov qword ptr [rax+16],64
 mov qword ptr [rax+24],64
 mov rdx,[rsi+16]
 mov [rax+32],rdx
 lea rdi,[rax+40]
 lea rsi,[rsi+48]
 add rsi,rdx
 mov ecx,16
 rep movsq
 mov rsi,[rbp+24]
 mov rcx,[rsi+16]
 add rsi,48
 rep movsb
 mov rdi,[rbp+784]
 mov rsi,[rbp+792]
 lea rdx,[rbp+720]
 mov ecx,64
 lea r8,[rbp+960]
 mov r9d,1229
 call wpa_commitment_hia
 test rax,rax
 jnz wpa_invariant_status
 mov qword ptr [rbx+16],15
 mov qword ptr [rbp+2640],3
 jmp wpa_exit
wpa_continue_record:
 /* Request allocation and record construction follow successful actual
  * clock acquisition. Clock refusal never substitutes a zero timestamp. */
 mov qword ptr [rbx+16],16
 mov rsi,[rbp+32]
 add rsi,80
 mov [rbp+808],rsi
 call wpa_map
 cmp rax,-4095
 jae wpa_alloc_errno
 mov [rbp+800],rax
 movabs rdx,0x31304255534e4157
 mov [rax],rdx
 mov rsi,[rbp+24]
 mov rdx,[rsi+8]
 mov [rax+8],rdx
 mov rdx,[rbx+232]
 mov [rax+16],rdx
 mov rdx,[rbx+240]
 mov [rax+24],rdx
 mov rdx,[rbx+40]
 mov [rax+32],rdx
 mov rdx,[rsi+16]
 mov [rax+40],rdx
 mov qword ptr [rax+48],64
 mov qword ptr [rax+56],64
 lea rdi,[rax+64]
 lea rsi,[rbp+720]
 mov ecx,8
 rep movsq
 mov rsi,[rbp+24]
 add rsi,48
 mov rcx,[rbp+32]
 sub rcx,48
 rep movsb
 /* The admitted worker has <=4096 bytes. Its shell token expands <=4n+2,
  * JSON expands each byte <=6, and all fixed fields fit well below65536.
  * 64*request_bytes+65536 is only a virtual output allocation bound; the
  * genuine finisher still measures, serializes and checks the late64MiB cap. */
 mov rsi,[rbp+32]
 shl rsi,6
 add rsi,65536
 mov [rbp+824],rsi
 call wpa_map
 cmp rax,-4095
 jae wpa_alloc_errno
 mov [rbp+816],rax
 mov rdi,[rbp+800]
 mov rsi,[rbp+808]
 mov rdx,rax
 mov rcx,[rbp+824]
 lea r8,[rbp+960]
 mov r9d,1229
 call wpa_record_hia
 test rax,rax
 jnz wpa_record_error
 mov rdx,[rbp+816]
 movabs rax,0x31304a474f4c4a57
 cmp [rdx],rax
 jne wpa_invariant
 mov rax,[rdx+8]
 mov rcx,[rbp+824]
 sub rcx,16
 cmp rax,rcx
 ja wpa_invariant
 mov [rbp+832],rax
 mov rsi,[rbp+24]
 mov rcx,[rsi+16]
 lea rsi,[rsi+112]
 add rsi,rcx
 lea rdi,[rbp+840]
 mov ecx,8
 rep movsq
 mov qword ptr [rbx+16],17
 mov rdi,[rbp+48]
 xor esi,esi
 mov edx,2
 mov eax,8
 syscall
 test rax,rax
 js wpa_std_errno
 mov qword ptr [rbx+16],18
 mov r12,[rbp+816]
 add r12,16
 mov r13,[rbp+832]
wpa_write_record:
 test r13,r13
 jz wpa_write_newline
 mov rdi,[rbp+48]
 mov rsi,r12
 mov rdx,r13
 mov eax,1
 syscall
 cmp rax,-4
 je wpa_write_record
 test rax,rax
 js wpa_std_errno
 jz wpa_write_zero
 add r12,rax
 sub r13,rax
 add [rbx+56],rax
 jmp wpa_write_record
wpa_write_newline:
 mov qword ptr [rbx+16],19
wpa_write_newline_retry:
 mov rdi,[rbp+48]
 lea rsi,[rip+wpa_lf]
 mov edx,1
 mov eax,1
 syscall
 cmp rax,-4
 je wpa_write_newline_retry
 test rax,rax
 js wpa_std_errno
 jz wpa_write_zero
 add [rbx+56],rax
 mov qword ptr [rbx+16],20
wpa_sync_file:
 mov rdi,[rbp+48]
 mov eax,74
 syscall
 cmp rax,-4
 je wpa_sync_file
 test rax,rax
 js wpa_std_errno
 mov qword ptr [rbx+104],1
 mov qword ptr [rbx+16],21
 mov edi,-100
 mov rsi,[rbp+88]
 mov edx,0x100
 lea rcx,[rbp+400]
 call wpm_file_metadata
 test rax,rax
 js wpa_std_errno
 mov rax,[rbp+400]
 mov [rbp+224],rax
 mov rax,[rbp+408]
 mov [rbp+232],rax
 mov qword ptr [rbx+16],22
 mov eax,4
 call wpa_manual_policy_call
 test rax,rax
 jz wpa_parent
 cmp rax,6
 jne wpa_invariant_status
 movabs rax,SEMANTICTAG+14
 jmp wpa_failure
wpa_parent:
 cmp qword ptr [rbp+80],0
 je wpa_success
 mov qword ptr [rbx+16],23
wpa_parent_open:
 mov edi,-100
 mov rsi,[rbp+64]
 mov edx,0x80000
 xor r10d,r10d
 mov eax,257
 syscall
 cmp rax,-4
 je wpa_parent_open
 test rax,rax
 js wpa_std_errno
 mov [rbp+56],rax
 mov qword ptr [rbx+16],24
wpa_parent_sync:
 mov rdi,[rbp+56]
 mov eax,74
 syscall
 cmp rax,-4
 je wpa_parent_sync
 test rax,rax
 js wpa_std_errno
 mov qword ptr [rbx+112],1
 mov rdi,[rbp+56]
 call wpm_file_close
 mov [rbx+88],rax
 mov qword ptr [rbp+56],-1
wpa_success:
 lea rdi,[rbx+128]
 lea rsi,[rbp+840]
 mov ecx,8
 rep movsq
 mov qword ptr [rbx+16],25
 mov qword ptr [rbp+2640],5
 jmp wpa_exit
wpa_replay_error:
 mov [rbx+272],rax
 cmp rax,8
 jne wpav2_replay_other_error
 mov rdx,[rbp+904]
 test rdx,rdx
 jz wpa_invariant
 movabs rcx,0x3230305344524157
 cmp [rdx],rcx
 jne wpa_invariant
 mov rcx,[rdx+8]
 cmp rcx,320
 jb wpa_invariant
 cmp rcx,[rbp+912]
 ja wpa_invariant
 mov [rbx+280],rdx
 mov rdx,[rbp+912]
 mov [rbx+288],rdx
 mov [rbx+296],rcx
 movabs rdx,0x32304e574f444157
 mov [rbx+304],rdx
 movabs rax,SEMANTICTAG+9
 jmp wpa_failure
wpav2_replay_other_error:
 mov rdx,rax
 shr rdx,32
 jnz wpa_invariant
 cmp eax,100
 je wpa_bad_frame
 cmp eax,104
 je wpa_hia_allocation
 cmp eax,1
 jb wpa_invariant
 cmp eax,11
 ja wpa_invariant
 cmp eax,6
 je wpa_utf8_error
 cmp eax,3
 jbe wpa_replay_domain
 inc eax
wpa_replay_domain:
 movabs rdx,SEMANTICTAG
 or rax,rdx
 jmp wpa_failure
wpa_utf8_error:
 cmp qword ptr [rbp+128],0
 je wpa_invariant
 mov qword ptr [rbp+160],2
 mov rdi,[rbp+128]
 add rdi,[rbp+32]
 mov rsi,[rbp+144]
 lea rdx,[rbx+256]
 mov ecx,16
 lea r8,[rbp+160]
 mov r9d,96
 call wpa_policy_hia
 cmp rax,1
 jne wpa_invariant_status
 movabs rax,SEMANTICTAG+7
 jmp wpa_failure
wpa_record_error:
 mov [rbx+272],rax
 cmp rax,4
 je wpa_capacity
 cmp rax,104
 je wpa_hia_allocation
 jmp wpa_invariant
wpa_capacity:
 movabs rax,SEMANTICTAG+5
 jmp wpa_failure
wpa_hia_allocation:
 movabs rax,ALLOCTAG+104
 jmp wpa_failure
wpa_bad_context:
 movabs rax,ABITAG+1
 jmp wpa_failure
wpa_bad_frame:
 movabs rax,ABITAG+2
 jmp wpa_failure
wpa_invariant_status:
 mov [rbx+272],rax
wpa_invariant:
 movabs rax,INVARIANTTAG+1
 jmp wpa_failure
wpa_path_nul:
 mov rax,-22
wpa_rustix_errno:
 neg rax
 movabs rdx,RUSTIXTAG
 or rax,rdx
 jmp wpa_failure
wpa_std_errno:
 neg rax
 movabs rdx,STDIOTAG
 or rax,rdx
 jmp wpa_failure
wpa_write_zero:
 movabs rax,STDIOTAG+65536
 jmp wpa_failure
wpa_allocate_overflow:
 mov rax,-12
wpa_alloc_errno:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
wpa_failure:
 mov [rbp+120],rax
 mov edx,eax
 mov [rbx+32],rdx
 shr rax,32
 mov [rbx+24],rax
 mov qword ptr [rbp+2640],1
 cmp qword ptr [rbp+2656],0
 je wpa_exit
 mov qword ptr [rbp+2640],4
wpa_exit:
 xor eax,eax
 RESTORE 56
.size wpa_begin_admission,.-wpa_begin_admission

wpa_policy_call:
 mov [rbp+160],rax
 mov rdi,[rbp+24]
 mov rsi,[rbp+32]
 lea rdx,[rbp+544]
 mov ecx,32
 lea r8,[rbp+160]
 mov r9d,96
 sub rsp,8
 call wpa_policy_hia
 add rsp,8
 ret
wpa_manual_policy_call:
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
wpa_map:
 xor edi,edi
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 ret

.section .rodata
wpa_empty: .byte 0
wpa_lf: .byte 10
.section .note.GNU-stack,"",@progbits
