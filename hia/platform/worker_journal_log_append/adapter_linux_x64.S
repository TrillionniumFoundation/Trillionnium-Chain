/* Complete append_event/append_progress composition. The independently built
 * HIA serializer owns DTO admission, exact measurement and JSON bytes. The
 * unchanged native journal owner owns ordinary append and all file effects.
 * This allocation/call/lifetime boundary is explicitly reviewed x86-64 ISA. */
.intel_syntax noprefix
.text
.set LOG_APPEND_MAGIC,0x00313050414c4a57
.set LOG_JSON_MAGIC,0x31304a474f4c4a57

.globl trnm_worker_journal_log_append_event_v1
.type trnm_worker_journal_log_append_event_v1,@function
trnm_worker_journal_log_append_event_v1:
 mov r9d,1
 jmp wjla_common
.size trnm_worker_journal_log_append_event_v1,.-trnm_worker_journal_log_append_event_v1

.globl trnm_worker_journal_log_append_progress_v1
.type trnm_worker_journal_log_append_progress_v1,@function
trnm_worker_journal_log_append_progress_v1:
 mov r9d,2
 jmp wjla_common
.size trnm_worker_journal_log_append_progress_v1,.-trnm_worker_journal_log_append_progress_v1

wjla_common:
 test r8,r8
 jz wjla_initial_abi
 test rsi,rsi
 js wjla_initial_abi
 test rcx,rcx
 js wjla_initial_abi
 test rdi,rdi
 jnz wjla_path_ok
 test rsi,rsi
 jnz wjla_initial_abi
wjla_path_ok:
 test rdx,rdx
 jnz wjla_record_ok
 test rcx,rcx
 jnz wjla_initial_abi
wjla_record_ok:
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
 jb wjla_bad_record
 mov rdx,[rsp+16]
 mov rax,[rdx+16]
 cmp rax,[rsp+40]
 jne wjla_bad_record
 /* A valid JSON string needs at most six bytes per input byte. The fixed
  * header, keys and all scalar fields fit well within1024 additional bytes.
  * Checked virtual allocation avoids a redundant full HIA measurement call;
  * the unchanged encoder still admits, measures and emits every actual byte. */
 mov rax,[rsp+24]
 imul rax,rax,6
 jo wjla_allocation_capacity
 add rax,1024
 jo wjla_allocation_capacity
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
 jae wjla_allocation_errno
 mov [rsp+48],rax
 mov rdi,[rsp+16]
 mov rsi,[rsp+24]
 mov rdx,rax
 mov rcx,[rsp+56]
 lea r8,[rsp+96]
 mov r9d,128
 call wjla_encode_hia
 test rax,rax
 jnz wjla_encode_error
 mov rdx,[rsp+48]
 movabs rcx,LOG_JSON_MAGIC
 cmp [rdx],rcx
 jne wjla_invariant
 mov rax,[rsp+56]
 sub rax,16
 mov rcx,[rdx+8]
 cmp rcx,rax
 ja wjla_invariant
 mov r8,[rsp+32]
 mov [r8+16],rcx
 mov qword ptr [r8+8],2
 /* The complete JSON exists before append: no file open, mkdir, lock or
  * capacity decision occurs in this adapter before this call. */
 mov rdi,[rsp]
 mov rsi,[rsp+8]
 add rdx,16
 add r8,32
 call trnm_worker_journal_append_v1
 jmp wjla_cleanup

wjla_bad_record:
 mov eax,102
wjla_encode_error:
 mov rdx,[rsp+32]
 mov [rdx+24],rax
 mov rcx,rax
 shr rcx,32
 jnz wjla_invariant
 cmp eax,102
 je wjla_encode_status
 cmp eax,103
 jne wjla_invariant
wjla_encode_status:
 movabs rdx,0xa00000000
 or rax,rdx
 jmp wjla_cleanup
wjla_invariant:
 movabs rax,0x400000002
 jmp wjla_cleanup
wjla_allocation_capacity:
 movabs rax,0x50000000c
 jmp wjla_cleanup
wjla_allocation_errno:
 neg rax
 movabs rdx,0x500000000
 or rax,rdx
wjla_cleanup:
 mov [rsp+64],rax
 mov rdi,[rsp+48]
 test rdi,rdi
 jz wjla_return
 mov rsi,[rsp+56]
 mov eax,11
 syscall
wjla_return:
 mov rax,[rsp+64]
 add rsp,280
 pop r15
 pop r14
 pop r13
 pop r12
 pop rbp
 pop rbx
 ret
wjla_initial_abi:
 movabs rax,0x400000001
 ret
.section .note.GNU-stack,"",@progbits
