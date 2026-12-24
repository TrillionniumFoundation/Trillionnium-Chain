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
.section .text
.globl trnm_worker_private_automatic_submission_v2
.type trnm_worker_private_automatic_submission_v2,@function
trnm_worker_private_automatic_submission_v2:
 SAVE 2232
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
 mov qword ptr [rsp+128],0
 mov qword ptr [rsp+144],0
 mov qword ptr [rsp+784],0
 mov qword ptr [rsp+800],0
 mov qword ptr [rsp+816],0
 mov qword ptr [rsp+904],0
 mov qword ptr [rsp+912],0
 mov rbx,r9
 mov rdi,r9
 xor eax,eax
 mov ecx,40
 cld
 rep stosq
 movabs rax,0x32304f5455415057
 mov [rbx],rax
 mov qword ptr [rbx+8],2
 movabs rax,0x8000000000000000
 mov [rbx+80],rax
 mov [rbx+88],rax
 lea rax,[rip+wpm_context]
 cmp [rsp],rax
 jne wpa_bad_context
 lea rdi,[rsp+160]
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
 mov rdi,[rsp+24]
 mov rsi,[rsp+32]
 lea rdx,[rsp+576]
 mov ecx,320
 lea r8,[rsp+960]
 mov r9d,1229
 call wpav2_replay_hia
 test rax,rax
 jnz wpa_replay_error
 movabs rax,0x3230304450524157
 cmp [rsp+576],rax
 jne wpa_invariant
 cmp qword ptr [rsp+584],0
 jne wpa_invariant
 /* Path::parent preserves its independent Some flag, including Some(""). */
 mov rdi,[rsp+8]
 mov rsi,[rsp+16]
 call wpm_path_parent
 mov [rsp+72],rax
 mov [rsp+80],rcx
 test rcx,rcx
 jz wpa_after_parent
 mov rsi,rax
 inc rsi
 jz wpa_allocate_overflow
 test rsi,rsi
 js wpa_allocate_overflow
 mov [rsp+104],rsi
 call wpa_map
 cmp rax,-4095
 jae wpa_alloc_errno
 mov [rsp+64],rax
 mov rdi,rax
 mov rsi,[rsp+8]
 mov rcx,[rsp+72]
 rep movsb
 mov byte ptr [rdi],0
 mov qword ptr [rbx+16],2
 mov rdi,[rsp+64]
 mov rsi,[rsp+72]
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
 mov rdi,[rsp]
 call wpm_context_acquire
 mov qword ptr [rsp+112],1
 mov qword ptr [rbx+16],4
 /* Exact rustix NUL check follows mkdir and the shared process mutex. */
 mov rdi,[rsp+8]
 mov rcx,[rsp+16]
 test rcx,rcx
 jz wpa_path_copy
 xor eax,eax
 repne scasb
 je wpa_path_nul
wpa_path_copy:
 mov rsi,[rsp+16]
 inc rsi
 jz wpa_allocate_overflow
 test rsi,rsi
 js wpa_allocate_overflow
 mov [rsp+96],rsi
 call wpa_map
 cmp rax,-4095
 jae wpa_alloc_errno
 mov [rsp+88],rax
 mov rdi,rax
 mov rsi,[rsp+8]
 mov rcx,[rsp+16]
 rep movsb
 mov byte ptr [rdi],0
 mov edi,-100
 mov rsi,[rsp+88]
 /* Source OFlags plus pinned rustix1.1.6's O_LARGEFILE. */
 mov edx,0xa8442
 mov r10d,384
 mov eax,257
 syscall
 test rax,rax
 js wpa_rustix_errno
 mov [rsp+48],rax
 mov qword ptr [rbx+16],5
 mov rdi,rax
 mov esi,2
 mov eax,73
 syscall
 test rax,rax
 js wpa_rustix_errno
 mov qword ptr [rbx+16],6
 mov rdi,[rsp+48]
 lea rsi,[rip+wpa_empty]
 mov edx,0x1000
 lea rcx,[rsp+256]
 call wpm_file_metadata
 test rax,rax
 js wpa_std_errno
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
 mov [rbx+64],rax
 mov rax,[rsp+264]
 mov [rsp+216],rax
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
 mov rdi,[rsp+48]
 xor esi,esi
 xor edx,edx
 mov eax,8
 syscall
 test rax,rax
 js wpa_std_errno
 /* The original reads through Take(MAX_LOG_BYTES+1), independent of the
  * original metadata length. Reserve that virtual extent; no row-count cap. */
 mov rsi,[rsp+32]
 add rsi,67108865
 jc wpa_allocate_overflow
 test rsi,rsi
 js wpa_allocate_overflow
 mov [rsp+136],rsi
 call wpa_map
 cmp rax,-4095
 jae wpa_alloc_errno
 mov [rsp+128],rax
 mov rdi,rax
 mov rsi,[rsp+24]
 mov rcx,[rsp+32]
 rep movsb
 mov qword ptr [rbx+16],10
wpa_read_history:
 mov rdx,67108865
 sub rdx,[rsp+144]
 jz wpa_replay
 mov rdi,[rsp+48]
 mov rsi,[rsp+128]
 add rsi,[rsp+32]
 add rsi,[rsp+144]
 xor eax,eax
 syscall
 cmp rax,-4
 je wpa_read_history
 test rax,rax
 js wpa_std_errno
 jz wpa_replay
 add [rsp+144],rax
 mov rcx,[rsp+144]
 mov [rbx+48],rcx
 jmp wpa_read_history
wpa_replay:
 mov qword ptr [rbx+16],11
 /* One owned result captures the first failing decode in this invocation.
  * Its lifetime is independent of the history mapping and filesystem path. */
 mov rsi,[rsp+144]
 add rsi,320
 jc wpa_allocate_overflow
 mov [rsp+912],rsi
 call wpa_map
 cmp rax,-4095
 jae wpa_alloc_errno
 mov [rsp+904],rax
 mov rdi,[rsp+128]
 mov rax,[rsp+144]
 mov [rdi+40],rax
 mov rsi,[rsp+32]
 add rsi,rax
 mov rdx,[rsp+904]
 mov rcx,[rsp+912]
 lea r8,[rsp+960]
 mov r9d,1229
 call wpav2_replay_hia
 test rax,rax
 jnz wpa_replay_error
 mov rsi,[rsp+904]
 lea rdi,[rsp+576]
 mov ecx,10
 rep movsq
 movabs rax,0x3230304450524157
 cmp [rsp+576],rax
 jne wpa_invariant
 cmp qword ptr [rsp+584],0
 je wpa_new_record
 cmp qword ptr [rsp+584],1
 jne wpa_invariant
 mov qword ptr [rbx+120],1
 lea rsi,[rsp+592]
 lea rdi,[rsp+840]
 mov ecx,8
 rep movsq
 mov qword ptr [rbx+16],12
 mov edi,-100
 mov rsi,[rsp+88]
 mov edx,0x100
 lea rcx,[rsp+400]
 call wpm_file_metadata
 test rax,rax
 js wpa_std_errno
 mov rax,[rsp+400]
 mov [rsp+224],rax
 mov rax,[rsp+408]
 mov [rsp+232],rax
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
 mov rsi,[rsp+32]
 sub rsi,8
 mov [rsp+792],rsi
 call wpa_map
 cmp rax,-4095
 jae wpa_alloc_errno
 mov [rsp+784],rax
 movabs rdx,0x31303048544d4357
 mov [rax],rdx
 mov rsi,[rsp+24]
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
 mov rsi,[rsp+24]
 mov rcx,[rsi+16]
 add rsi,48
 rep movsb
 mov rdi,[rsp+784]
 mov rsi,[rsp+792]
 lea rdx,[rsp+720]
 mov ecx,64
 lea r8,[rsp+960]
 mov r9d,1229
 call wpa_commitment_hia
 test rax,rax
 jnz wpa_invariant_status
 mov qword ptr [rbx+16],15
 lea rdi,[rbx+192]
 call trnm_worker_now_ms_v1
 test rax,rax
 jnz wpa_failure
 /* Request allocation and record construction follow successful actual
  * clock acquisition. Clock refusal never substitutes a zero timestamp. */
 mov qword ptr [rbx+16],16
 mov rsi,[rsp+32]
 add rsi,80
 mov [rsp+808],rsi
 call wpa_map
 cmp rax,-4095
 jae wpa_alloc_errno
 mov [rsp+800],rax
 movabs rdx,0x31304255534e4157
 mov [rax],rdx
 mov rsi,[rsp+24]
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
 lea rsi,[rsp+720]
 mov ecx,8
 rep movsq
 mov rsi,[rsp+24]
 add rsi,48
 mov rcx,[rsp+32]
 sub rcx,48
 rep movsb
 /* The admitted worker has <=4096 bytes. Its shell token expands <=4n+2,
  * JSON expands each byte <=6, and all fixed fields fit well below65536.
  * 64*request_bytes+65536 is only a virtual output allocation bound; the
  * genuine finisher still measures, serializes and checks the late64MiB cap. */
 mov rsi,[rsp+32]
 shl rsi,6
 add rsi,65536
 mov [rsp+824],rsi
 call wpa_map
 cmp rax,-4095
 jae wpa_alloc_errno
 mov [rsp+816],rax
 mov rdi,[rsp+800]
 mov rsi,[rsp+808]
 mov rdx,rax
 mov rcx,[rsp+824]
 lea r8,[rsp+960]
 mov r9d,1229
 call wpa_record_hia
 test rax,rax
 jnz wpa_record_error
 mov rdx,[rsp+816]
 movabs rax,0x31304a474f4c4a57
 cmp [rdx],rax
 jne wpa_invariant
 mov rax,[rdx+8]
 mov rcx,[rsp+824]
 sub rcx,16
 cmp rax,rcx
 ja wpa_invariant
 mov [rsp+832],rax
 mov rsi,[rsp+24]
 mov rcx,[rsi+16]
 lea rsi,[rsi+112]
 add rsi,rcx
 lea rdi,[rsp+840]
 mov ecx,8
 rep movsq
 mov qword ptr [rbx+16],17
 mov rdi,[rsp+48]
 xor esi,esi
 mov edx,2
 mov eax,8
 syscall
 test rax,rax
 js wpa_std_errno
 mov qword ptr [rbx+16],18
 mov r12,[rsp+816]
 add r12,16
 mov r13,[rsp+832]
wpa_write_record:
 test r13,r13
 jz wpa_write_newline
 mov rdi,[rsp+48]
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
 mov rdi,[rsp+48]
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
 mov rdi,[rsp+48]
 mov eax,74
 syscall
 cmp rax,-4
 je wpa_sync_file
 test rax,rax
 js wpa_std_errno
 mov qword ptr [rbx+104],1
 mov qword ptr [rbx+16],21
 mov edi,-100
 mov rsi,[rsp+88]
 mov edx,0x100
 lea rcx,[rsp+400]
 call wpm_file_metadata
 test rax,rax
 js wpa_std_errno
 mov rax,[rsp+400]
 mov [rsp+224],rax
 mov rax,[rsp+408]
 mov [rsp+232],rax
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
 cmp qword ptr [rsp+80],0
 je wpa_success
 mov qword ptr [rbx+16],23
wpa_parent_open:
 mov edi,-100
 mov rsi,[rsp+64]
 mov edx,0x80000
 xor r10d,r10d
 mov eax,257
 syscall
 cmp rax,-4
 je wpa_parent_open
 test rax,rax
 js wpa_std_errno
 mov [rsp+56],rax
 mov qword ptr [rbx+16],24
wpa_parent_sync:
 mov rdi,[rsp+56]
 mov eax,74
 syscall
 cmp rax,-4
 je wpa_parent_sync
 test rax,rax
 js wpa_std_errno
 mov qword ptr [rbx+112],1
wpa_success:
 lea rdi,[rbx+128]
 lea rsi,[rsp+840]
 mov ecx,8
 rep movsq
 mov qword ptr [rbx+16],25
 xor eax,eax
 jmp wpa_failure
wpa_replay_error:
 mov [rbx+272],rax
 cmp rax,8
 jne wpav2_replay_other_error
 mov rdx,[rsp+904]
 test rdx,rdx
 jz wpa_invariant
 movabs rcx,0x3230305344524157
 cmp [rdx],rcx
 jne wpa_invariant
 mov rcx,[rdx+8]
 cmp rcx,320
 jb wpa_invariant
 cmp rcx,[rsp+912]
 ja wpa_invariant
 mov [rbx+280],rdx
 mov rdx,[rsp+912]
 mov [rbx+288],rdx
 mov [rbx+296],rcx
 movabs rdx,0x32304e574f444157
 mov [rbx+304],rdx
 mov qword ptr [rsp+904],0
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
 cmp qword ptr [rsp+128],0
 je wpa_invariant
 mov qword ptr [rsp+160],2
 mov rdi,[rsp+128]
 add rdi,[rsp+32]
 mov rsi,[rsp+144]
 lea rdx,[rbx+256]
 mov ecx,16
 lea r8,[rsp+160]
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
 mov [rsp+120],rax
 mov edx,eax
 mov [rbx+32],rdx
 shr rax,32
 mov [rbx+24],rax
 /* Parent temporary drops first; memory owners then end their loans before
  * the retained File drops and the same process-local mutex is released. */
 cmp qword ptr [rsp+56],-1
 je wpa_free_record
 mov rdi,[rsp+56]
 call wpm_file_close
 mov [rbx+88],rax
wpa_free_record:
 cmp qword ptr [rsp+816],0
 je wpa_free_record_request
 mov rdi,[rsp+816]
 mov rsi,[rsp+824]
 mov eax,11
 syscall
wpa_free_record_request:
 cmp qword ptr [rsp+800],0
 je wpa_free_commitment
 mov rdi,[rsp+800]
 mov rsi,[rsp+808]
 mov eax,11
 syscall
wpa_free_commitment:
 cmp qword ptr [rsp+784],0
 je wpa_free_history
 mov rdi,[rsp+784]
 mov rsi,[rsp+792]
 mov eax,11
 syscall
wpa_free_history:
 cmp qword ptr [rsp+904],0
 je wpav2_free_history
 mov rdi,[rsp+904]
 mov rsi,[rsp+912]
 mov eax,11
 syscall
wpav2_free_history:
 cmp qword ptr [rsp+128],0
 je wpa_close_file
 mov rdi,[rsp+128]
 mov rsi,[rsp+136]
 mov eax,11
 syscall
wpa_close_file:
 cmp qword ptr [rsp+48],-1
 je wpa_release_mutex
 mov rdi,[rsp+48]
 call wpm_file_close
 mov [rbx+80],rax
wpa_release_mutex:
 cmp qword ptr [rsp+112],0
 je wpa_free_paths
 mov rdi,[rsp]
 call wpm_context_release
 mov qword ptr [rbx+96],1
wpa_free_paths:
 cmp qword ptr [rsp+88],0
 je wpa_free_parent
 mov rdi,[rsp+88]
 mov rsi,[rsp+96]
 mov eax,11
 syscall
wpa_free_parent:
 cmp qword ptr [rsp+64],0
 je wpa_return
 mov rdi,[rsp+64]
 mov rsi,[rsp+104]
 mov eax,11
 syscall
wpa_return:
 mov rax,[rsp+120]
 RESTORE 2232
.size trnm_worker_private_automatic_submission_v2,.-trnm_worker_private_automatic_submission_v2

/* These helper offsets include the helper's pushed return address. */
wpa_policy_call:
 mov [rsp+168],rax
 mov rdi,[rsp+32]
 mov rsi,[rsp+40]
 lea rdx,[rsp+552]
 mov ecx,32
 lea r8,[rsp+168]
 mov r9d,96
 sub rsp,8
 call wpa_policy_hia
 add rsp,8
 ret
wpa_manual_policy_call:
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
wpa_map:
 xor edi,edi
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 ret

/* Result ownership is move-only. The caller must serialize access and must
 * release an owned diagnostic before reusing the result for another call.
 * An already released or non-diagnostic v2 result is an idempotent no-op. */
.globl trnm_worker_private_automatic_diagnostic_release_v2
.type trnm_worker_private_automatic_diagnostic_release_v2,@function
trnm_worker_private_automatic_diagnostic_release_v2:
 test rdi,rdi
 jz wpav2_release_bad
 movabs rax,0x32304f5455415057
 cmp [rdi],rax
 jne wpav2_release_bad
 cmp qword ptr [rdi+8],2
 jne wpav2_release_bad
 cmp qword ptr [rdi+312],0
 jne wpav2_release_bad
 mov rax,[rdi+280]
 or rax,[rdi+288]
 or rax,[rdi+296]
 or rax,[rdi+304]
 jz wpav2_release_ok
 cmp qword ptr [rdi+24],3
 jne wpav2_release_bad
 cmp qword ptr [rdi+32],9
 jne wpav2_release_bad
 movabs rax,0x32304e574f444157
 cmp [rdi+304],rax
 jne wpav2_release_bad
 mov rax,[rdi+280]
 test rax,rax
 jz wpav2_release_bad
 test rax,4095
 jnz wpav2_release_bad
 mov rsi,[rdi+288]
 cmp rsi,320
 jb wpav2_release_bad
 cmp rsi,67109184
 ja wpav2_release_bad
 mov rdx,[rdi+296]
 cmp rdx,320
 jb wpav2_release_bad
 cmp rdx,rsi
 ja wpav2_release_bad
 mov r8,rdi
 mov rdi,rax
 mov eax,11
 syscall
 test rax,rax
 js wpav2_release_errno
 mov qword ptr [r8+280],0
 mov qword ptr [r8+288],0
 mov qword ptr [r8+296],0
 mov qword ptr [r8+304],0
wpav2_release_ok:
 xor eax,eax
 ret
wpav2_release_bad:
 movabs rax,ABITAG+3
 ret
wpav2_release_errno:
 neg rax
 movabs rdx,STDIOTAG
 or rax,rdx
 ret
.size trnm_worker_private_automatic_diagnostic_release_v2,.-trnm_worker_private_automatic_diagnostic_release_v2

.section .rodata
wpa_empty: .byte 0
wpa_lf: .byte 10
.section .note.GNU-stack,"",@progbits
