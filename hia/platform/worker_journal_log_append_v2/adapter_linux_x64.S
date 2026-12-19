/* Complete append_event/append_progress composition. The independently built
 * HIA serializer owns DTO admission, exact measurement and JSON bytes. The
 * unchanged native journal owner owns ordinary append and all file effects.
 * This allocation/call/lifetime boundary is explicitly reviewed x86-64 ISA. */
.intel_syntax noprefix
.text
.set LOG_APPEND_MAGIC,0x00323050414c4a57
.set LOG_JSON_MAGIC,0x31304a474f4c4a57

.globl trnm_worker_journal_log_append_event_v2
.type trnm_worker_journal_log_append_event_v2,@function
trnm_worker_journal_log_append_event_v2:
 mov r10,r9
 mov r9d,1
 jmp wjla2_common
.size trnm_worker_journal_log_append_event_v2,.-trnm_worker_journal_log_append_event_v2

.globl trnm_worker_journal_log_append_progress_v2
.type trnm_worker_journal_log_append_progress_v2,@function
trnm_worker_journal_log_append_progress_v2:
 mov r10,r9
 mov r9d,2
 jmp wjla2_common
.size trnm_worker_journal_log_append_progress_v2,.-trnm_worker_journal_log_append_progress_v2

wjla2_common:
 test r10,r10
 jz wjla2_initial_abi
 test r8,r8
 jz wjla2_initial_abi
 test rsi,rsi
 js wjla2_initial_abi
 test rcx,rcx
 js wjla2_initial_abi
 test rdi,rdi
 jnz wjla2_path_ok
 test rsi,rsi
 jnz wjla2_initial_abi
wjla2_path_ok:
 test rdx,rdx
 jnz wjla2_record_ok
 test rcx,rcx
 jnz wjla2_initial_abi
wjla2_record_ok:
 push rbx
 push rbp
 push r12
 push r13
 push r14
 push r15
 sub rsp,280
 mov [rsp],rdi
 mov [rsp+8],rsi
 mov [rsp+16],rdx
 mov [rsp+24],rcx
 mov [rsp+32],r8
 mov [rsp+40],r9
 mov [rsp+72],r10
 mov qword ptr [r10],0
 mov qword ptr [rsp+48],0
 mov qword ptr [rsp+56],0
 mov rdi,r8
 xor eax,eax
 mov ecx,12
 cld
 rep stosq
 movabs rax,LOG_APPEND_MAGIC
 mov [r8],rax
 mov qword ptr [r8+8],1
 /* Type discrimination is private ABI admission, before serialization or I/O.
  * SubmissionRecord never reaches the ordinary append owner through this API. */
 cmp qword ptr [rsp+24],24
 jb wjla2_bad_record
 mov rdx,[rsp+16]
 mov rax,[rdx+16]
 cmp rax,[rsp+40]
 jne wjla2_bad_record
 /* A valid JSON string needs at most six bytes per input byte. The fixed
  * header, keys and all scalar fields fit well within1024 additional bytes.
  * Checked virtual allocation avoids a redundant full HIA measurement call;
  * the unchanged encoder still admits, measures and emits every actual byte. */
 mov rax,[rsp+24]
 imul rax,rax,6
 jo wjla2_allocation_capacity
 add rax,1024
 jo wjla2_allocation_capacity
 mov [rsp+56],rax
 xor edi,edi
 mov rsi,rax
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 cmp rax,-4095
 jae wjla2_allocation_errno
 mov [rsp+48],rax
 mov rdi,[rsp+16]
 mov rsi,[rsp+24]
 mov rdx,rax
 mov rcx,[rsp+56]
 lea r8,[rsp+96]
 mov r9d,128
 call wjla2_encode_hia
 test rax,rax
 jnz wjla2_encode_error
 mov rdx,[rsp+48]
 movabs rcx,LOG_JSON_MAGIC
 cmp [rdx],rcx
 jne wjla2_invariant
 mov rax,[rsp+56]
 sub rax,16
 mov rcx,[rdx+8]
 cmp rcx,rax
 ja wjla2_invariant
 mov r8,[rsp+32]
 mov [r8+16],rcx
 mov qword ptr [r8+8],2
 /* The complete JSON exists before append: no file open, mkdir, lock or
  * capacity decision occurs in this adapter before this call. */
 mov rdi,[rsp]
 mov rsi,[rsp+8]
 add rdx,16
 add r8,32
 mov r9,[rsp+72]
 call trnm_worker_journal_append_v2
 jmp wjla2_cleanup

wjla2_bad_record:
 mov eax,102
wjla2_encode_error:
 mov rdx,[rsp+32]
 mov [rdx+24],rax
 mov rcx,rax
 shr rcx,32
 jnz wjla2_invariant
 cmp eax,102
 je wjla2_encode_status
 cmp eax,103
 jne wjla2_invariant
wjla2_encode_status:
 movabs rdx,0xa00000000
 or rax,rdx
 jmp wjla2_cleanup
wjla2_invariant:
 movabs rax,0x400000002
 jmp wjla2_cleanup
wjla2_allocation_capacity:
 movabs rax,0x50000000c
 jmp wjla2_cleanup
wjla2_allocation_errno:
 neg rax
 movabs rdx,0x500000000
 or rax,rdx
wjla2_cleanup:
 mov [rsp+64],rax
 mov rdi,[rsp+48]
 test rdi,rdi
 jz wjla2_return
 mov rsi,[rsp+56]
 mov eax,11
 syscall
wjla2_return:
 mov rax,[rsp+64]
 add rsp,280
 pop r15
 pop r14
 pop r13
 pop r12
 pop rbp
 pop rbx
 ret
wjla2_initial_abi:
 movabs rax,0x400000001
 ret

/* Borrow typed Event/Progress fields without a hosted serialization arena.
 * Retain the complete original v1 text above, including its cleanup. */
.globl trnm_worker_journal_append_log_borrowed_v2
.type trnm_worker_journal_append_log_borrowed_v2,@function
trnm_worker_journal_append_log_borrowed_v2:
 test r9,r9
 jz wjla2_initial_abi
 test r8,r8
 jz wjla2_initial_abi
 test rdx,rdx
 jz wjla2_initial_abi
 cmp rcx,128
 jne wjla2_initial_abi
 test rsi,rsi
 js wjla2_initial_abi
 test rdi,rdi
 jnz wjla2_borrowed_path_pointer
 test rsi,rsi
 jnz wjla2_initial_abi
wjla2_borrowed_path_pointer:
 push rbx
 push rbp
 push r12
 push r13
 push r14
 push r15
 sub rsp,88
 mov [rsp],rdi
 mov [rsp+8],rsi
 mov [rsp+16],rdx
 mov [rsp+32],r8
 mov [rsp+72],r9
 mov qword ptr [r9],0
 mov qword ptr [rsp+40],0
 mov qword ptr [rsp+48],0
 /* Frame and output alias checks precede every caller-visible write. */
 mov r12,r8
 add r12,96
 jc wjla2_borrowed_bad_frame
 mov rax,rdx
 add rax,128
 jc wjla2_borrowed_bad_frame
 cmp rdx,r12
 jae wjla2_borrowed_frame_disjoint
 cmp r8,rax
 jb wjla2_borrowed_bad_frame
wjla2_borrowed_frame_disjoint:
 test rsi,rsi
 jz wjla2_borrowed_path_disjoint
 mov rax,rdi
 add rax,rsi
 jc wjla2_borrowed_bad_frame
 cmp rdi,r12
 jae wjla2_borrowed_path_disjoint
 cmp r8,rax
 jb wjla2_borrowed_bad_frame
wjla2_borrowed_path_disjoint:
 movabs rax,0x00313042464c4a57
 cmp [rdx],rax
 jne wjla2_borrowed_bad_frame
 cmp qword ptr [rdx+8],128
 jne wjla2_borrowed_bad_frame
 mov rax,[rdx+16]
 cmp rax,1
 jb wjla2_borrowed_bad_frame
 cmp rax,2
 ja wjla2_borrowed_bad_frame
 mov [rsp+24],rax
 mov qword ptr [rsp+64],4
 cmp eax,2
 jne wjla2_borrowed_event_rc
 mov rax,[rdx+48]
 or rax,[rdx+56]
 or rax,[rdx+112]
 or rax,[rdx+120]
 jnz wjla2_borrowed_bad_frame
 mov qword ptr [rsp+64],3
 jmp wjla2_borrowed_fields
wjla2_borrowed_event_rc:
 mov rax,[rdx+48]
 shr rax,32
 jnz wjla2_borrowed_bad_frame
 mov rax,[rdx+56]
 shr rax,32
 jnz wjla2_borrowed_bad_frame
wjla2_borrowed_fields:
 lea r13,[rdx+64]
 mov r14,[rsp+64]
wjla2_borrowed_validate_field:
 mov rcx,[r13+8]
 test rcx,rcx
 js wjla2_borrowed_bad_frame
 jz wjla2_borrowed_next_field
 mov rdx,[r13]
 test rdx,rdx
 jz wjla2_borrowed_bad_frame
 mov rax,rdx
 add rax,rcx
 jc wjla2_borrowed_bad_frame
 cmp rdx,r12
 jae wjla2_borrowed_next_field
 cmp r8,rax
 jb wjla2_borrowed_bad_frame
wjla2_borrowed_next_field:
 add r13,16
 dec r14
 jnz wjla2_borrowed_validate_field
 mov rdi,r8
 xor eax,eax
 mov ecx,12
 cld
 rep stosq
 movabs rax,LOG_APPEND_MAGIC
 mov [r8],rax
 mov qword ptr [r8+8],1
 /* No clock or early journal-size decision. The original serializer runs
  * after this private DTO is complete and before any filesystem effect. */
 mov rdx,[rsp+16]
 lea r13,[rdx+64]
 mov r14,[rsp+64]
 mov eax,256
wjla2_borrowed_sum:
 add rax,[r13+8]
 jo wjla2_borrowed_capacity
 add r13,16
 dec r14
 jnz wjla2_borrowed_sum
 mov [rsp+40],rax
 xor edi,edi
 mov rsi,rax
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 cmp rax,-4095
 jae wjla2_borrowed_errno
 mov [rsp+48],rax
 mov rdi,rax
 xor eax,eax
 mov ecx,32
 cld
 rep stosq
 mov rdx,[rsp+48]
 movabs rax,0x313052474f4c4a57
 mov [rdx],rax
 mov rax,[rsp+40]
 mov [rdx+8],rax
 mov rax,[rsp+24]
 mov [rdx+16],rax
 mov rsi,[rsp+16]
 mov rax,[rsi+48]
 mov [rdx+24],rax
 mov rax,[rsi+56]
 mov [rdx+32],rax
 mov rax,[rsi+24]
 mov [rdx+96],rax
 mov rax,[rsi+32]
 mov [rdx+104],rax
 mov rax,[rsi+40]
 mov [rdx+112],rax
 mov eax,15
 cmp qword ptr [rsp+24],1
 je wjla2_borrowed_mask
 mov eax,7
wjla2_borrowed_mask:
 mov [rdx+120],rax
 lea r13,[rsi+64]
 lea r14,[rdx+128]
 lea r15,[rdx+256]
 xor ebp,ebp
 mov r12,[rsp+64]
wjla2_borrowed_copy:
 mov [r14],rbp
 mov rcx,[r13+8]
 mov [r14+8],rcx
 add rbp,rcx
 mov rsi,[r13]
 mov rdi,r15
 rep movsb
 mov r15,rdi
 add r13,16
 add r14,16
 dec r12
 jnz wjla2_borrowed_copy
 mov [rdx+224],rbp
 mov rdi,[rsp]
 mov rsi,[rsp+8]
 mov rdx,[rsp+48]
 mov rcx,[rsp+40]
 mov r8,[rsp+32]
 mov r9,[rsp+24]
 mov r10,[rsp+72]
 call wjla2_common
 jmp wjla2_borrowed_cleanup
wjla2_borrowed_bad_frame:
 movabs rax,0x400000001
 jmp wjla2_borrowed_cleanup
wjla2_borrowed_capacity:
 movabs rax,0x50000000c
 jmp wjla2_borrowed_cleanup
wjla2_borrowed_errno:
 neg rax
 movabs rdx,0x500000000
 or rax,rdx
wjla2_borrowed_cleanup:
 mov [rsp+56],rax
 mov rdi,[rsp+48]
 test rdi,rdi
 jz wjla2_borrowed_return
 mov rsi,[rsp+40]
 mov eax,11
 syscall
wjla2_borrowed_return:
 mov rax,[rsp+56]
 add rsp,88
 pop r15
 pop r14
 pop r13
 pop r12
 pop rbp
 pop rbx
 ret
.size trnm_worker_journal_append_log_borrowed_v2,.-trnm_worker_journal_append_log_borrowed_v2
.section .note.GNU-stack,"",@progbits
