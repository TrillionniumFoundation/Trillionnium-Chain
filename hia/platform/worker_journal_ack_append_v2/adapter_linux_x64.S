/* Reviewed allocation and call boundary; genuine HIA owns time conversion and Ack JSON. */
.intel_syntax noprefix
.text
.set LOG_APPEND_MAGIC,0x0032304f41414a57
.set LOG_JSON_MAGIC,0x31304a4b43414a57
.globl trnm_worker_journal_append_ack_v2
.type trnm_worker_journal_append_ack_v2,@function
trnm_worker_journal_append_ack_v2:
 test r9,r9
 jz wjaa_initial_abi
 test r8,r8
 jz wjaa_initial_abi
 test rsi,rsi
 js wjaa_initial_abi
 test rcx,rcx
 js wjaa_initial_abi
 test rdi,rdi
 jnz wjaa_path_ok
 test rsi,rsi
 jnz wjaa_initial_abi
wjaa_path_ok:
 test rdx,rdx
 jnz wjaa_record_ok
 test rcx,rcx
 jnz wjaa_initial_abi
wjaa_record_ok:
 push rbx
 push rbp
 push r12
 push r13
 push r14
 push r15
 sub rsp,312
 mov [rsp],rdi
 mov [rsp+8],rsi
 mov [rsp+16],rdx
 mov [rsp+24],rcx
 mov [rsp+32],r8
 mov [rsp+80],r9
 mov qword ptr [r9],0
 mov qword ptr [rsp+48],0
 mov qword ptr [rsp+56],0
 mov qword ptr [rsp+72],0
 mov rdi,r8
 xor eax,eax
 mov ecx,20
 cld
 rep stosq
 movabs rax,LOG_APPEND_MAGIC
 mov [r8],rax
 mov qword ptr [r8+8],0
 cmp qword ptr [rsp+24],256
 jb wjaa_bad_record
 mov qword ptr [r8+8],1
 lea rdi,[r8+32]
 call wjaa2_now_ms
 test rax,rax
 jnz wjaa_cleanup
 mov r8,[rsp+32]
 mov qword ptr [r8+8],2
 /* A valid JSON string needs at most six bytes per input byte. The fixed
  * header, keys and all scalar fields fit well within1024 additional bytes.
  * Checked virtual allocation avoids a redundant full HIA measurement call;
  * the unchanged encoder still admits, measures and emits every actual byte. */
 mov rax,[rsp+24]
 imul rax,rax,6
 jo wjaa_allocation_capacity
 add rax,1024
 jo wjaa_allocation_capacity
 mov [rsp+56],rax
 xor edi,edi
 mov rsi,[rsp+24]
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 cmp rax,-4095
 jae wjaa_allocation_errno
 mov [rsp+72],rax
 mov rdi,rax
 mov rsi,[rsp+16]
 mov rcx,[rsp+24]
 cld
 rep movsb
 mov rdx,[rsp+72]
 mov r8,[rsp+32]
 mov rax,[r8+72]
 mov [rdx+96],rax
 mov rax,[r8+80]
 mov [rdx+104],rax
wjaa_allocate_output:
 xor edi,edi
 mov rsi,[rsp+56]
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 cmp rax,-4095
 jae wjaa_allocation_errno
 mov [rsp+48],rax
 mov rdi,[rsp+72]
 mov rsi,[rsp+24]
 mov rdx,rax
 mov rcx,[rsp+56]
 lea r8,[rsp+96]
 mov r9d,128
 call wjaa2_encode_hia
 test rax,rax
 jnz wjaa_encode_error
 mov rdx,[rsp+48]
 movabs rcx,LOG_JSON_MAGIC
 cmp [rdx],rcx
 jne wjaa_invariant
 mov rax,[rsp+56]
 sub rax,16
 mov rcx,[rdx+8]
 cmp rcx,rax
 ja wjaa_invariant
 mov r8,[rsp+32]
 mov [r8+16],rcx
 mov qword ptr [r8+8],3
 /* The complete JSON exists before append: no file open, mkdir, lock or
  * capacity decision occurs in this adapter before this call. */
 mov rdi,[rsp]
 mov rsi,[rsp+8]
 add rdx,16
 add r8,96
 mov r9,[rsp+80]
 call trnm_worker_journal_append_v2
 jmp wjaa_cleanup

wjaa_bad_record:
 mov eax,102
wjaa_encode_error:
 mov rdx,[rsp+32]
 mov [rdx+24],rax
 mov rcx,rax
 shr rcx,32
 jnz wjaa_invariant
 cmp eax,102
 je wjaa_encode_status
 cmp eax,103
 jne wjaa_invariant
wjaa_encode_status:
 movabs rdx,0xa00000000
 or rax,rdx
 jmp wjaa_cleanup
wjaa_invariant:
 movabs rax,0x400000002
 jmp wjaa_cleanup
wjaa_allocation_capacity:
 movabs rax,0x50000000c
 jmp wjaa_cleanup
wjaa_allocation_errno:
 neg rax
 movabs rdx,0x500000000
 or rax,rdx
wjaa_cleanup:
 mov [rsp+64],rax
 mov rdi,[rsp+48]
 test rdi,rdi
 jz wjaa_drop_record
 mov rsi,[rsp+56]
 mov eax,11
 syscall
wjaa_drop_record:
 mov rdi,[rsp+72]
 test rdi,rdi
 jz wjaa_return
 mov rsi,[rsp+24]
 mov eax,11
 syscall
wjaa_return:
 mov rax,[rsp+64]
 add rsp,312
 pop r15
 pop r14
 pop r13
 pop r12
 pop rbp
 pop rbx
 ret
wjaa_initial_abi:
 movabs rax,0x400000001
 ret
.size trnm_worker_journal_append_ack_v2,.-trnm_worker_journal_append_ack_v2

/* Borrowed fields let Rust retain the original clock-before-allocation order.
 * Framing and output alias validation have no observable side effects. Valid
 * input spans remain caller-owned and immutable for the complete call. */
.globl trnm_worker_journal_append_ack_borrowed_v2
.type trnm_worker_journal_append_ack_borrowed_v2,@function
trnm_worker_journal_append_ack_borrowed_v2:
 test r9,r9
 jz wjaa_initial_abi
 test r8,r8
 jz wjaa_initial_abi
 cmp rcx,144
 jne wjaa_initial_abi
 test rdx,rdx
 jz wjaa_initial_abi
 test rsi,rsi
 js wjaa_initial_abi
 test rdi,rdi
 jnz wjaa_borrowed_path_ok
 test rsi,rsi
 jnz wjaa_initial_abi
wjaa_borrowed_path_ok:
 push rbx
 push rbp
 push r12
 push r13
 push r14
 push r15
 sub rsp,312
 mov [rsp],rdi
 mov [rsp+8],rsi
 mov [rsp+16],rdx
 mov [rsp+24],rcx
 mov [rsp+32],r8
 mov [rsp+80],r9
 mov qword ptr [r9],0
 mov qword ptr [rsp+48],0
 mov qword ptr [rsp+56],0
 mov qword ptr [rsp+72],0
 mov r12,r8
 add r12,160
 jc wjaa_borrowed_bad_frame
 mov rax,rdx
 add rax,144
 jc wjaa_borrowed_bad_frame
 cmp rdx,r12
 jae wjaa_borrowed_frame_disjoint
 cmp r8,rax
 jb wjaa_borrowed_bad_frame
wjaa_borrowed_frame_disjoint:
 test rsi,rsi
 jz wjaa_borrowed_path_disjoint
 mov rax,rdi
 add rax,rsi
 jc wjaa_borrowed_bad_frame
 cmp rdi,r12
 jae wjaa_borrowed_path_disjoint
 cmp r8,rax
 jb wjaa_borrowed_bad_frame
wjaa_borrowed_path_disjoint:
 movabs rax,0x0031304246414a57
 cmp [rdx],rax
 jne wjaa_borrowed_bad_frame
 cmp qword ptr [rdx+8],144
 jne wjaa_borrowed_bad_frame
 cmp qword ptr [rdx+24],1
 jne wjaa_borrowed_bad_frame
 lea r13,[rdx+24]
 mov r14d,5
wjaa_borrowed_validate_field:
 mov rax,[r13]
 cmp rax,1
 ja wjaa_borrowed_bad_frame
 test rax,rax
 jnz wjaa_borrowed_present_field
 mov rax,[r13+8]
 or rax,[r13+16]
 jnz wjaa_borrowed_bad_frame
 jmp wjaa_borrowed_next_field
wjaa_borrowed_present_field:
 mov rcx,[r13+16]
 test rcx,rcx
 js wjaa_borrowed_bad_frame
 jz wjaa_borrowed_next_field
 mov rdx,[r13+8]
 test rdx,rdx
 jz wjaa_borrowed_bad_frame
 mov rax,rdx
 add rax,rcx
 jc wjaa_borrowed_bad_frame
 cmp rdx,r12
 jae wjaa_borrowed_next_field
 cmp r8,rax
 jb wjaa_borrowed_bad_frame
wjaa_borrowed_next_field:
 add r13,24
 dec r14d
 jnz wjaa_borrowed_validate_field
 mov rdi,r8
 xor eax,eax
 mov ecx,20
 cld
 rep stosq
 movabs rax,LOG_APPEND_MAGIC
 mov [r8],rax
 mov qword ptr [r8+8],1
 lea rdi,[r8+32]
 call wjaa2_now_ms
 test rax,rax
 jnz wjaa_cleanup
 mov r8,[rsp+32]
 mov qword ptr [r8+8],2
 /* Capacity arithmetic and both mappings follow the clock. */
 mov rdx,[rsp+16]
 lea r13,[rdx+24]
 mov r14d,5
 mov eax,256
wjaa_borrowed_sum:
 add rax,[r13+16]
 jo wjaa_allocation_capacity
 add r13,24
 dec r14d
 jnz wjaa_borrowed_sum
 mov [rsp+24],rax
 imul rax,rax,6
 jo wjaa_allocation_capacity
 add rax,1024
 jo wjaa_allocation_capacity
 mov [rsp+56],rax
 xor edi,edi
 mov rsi,[rsp+24]
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 cmp rax,-4095
 jae wjaa_allocation_errno
 mov [rsp+72],rax
 mov rdi,rax
 xor eax,eax
 mov ecx,32
 cld
 rep stosq
 mov rdx,[rsp+72]
 movabs rax,0x3130524b43414a57
 mov [rdx],rax
 mov rax,[rsp+24]
 mov [rdx+8],rax
 mov qword ptr [rdx+80],-1
 mov r8,[rsp+32]
 mov rax,[r8+72]
 mov [rdx+96],rax
 mov rax,[r8+80]
 mov [rdx+104],rax
 mov rsi,[rsp+16]
 mov rax,[rsi+16]
 mov [rdx+112],rax
 lea r13,[rsi+24]
 lea r14,[rdx+128]
 lea r15,[rdx+256]
 xor ebp,ebp
 mov ebx,1
 mov r12d,5
wjaa_borrowed_copy_field:
 cmp qword ptr [r13],0
 je wjaa_borrowed_copy_next
 mov [r14],rbp
 mov rcx,[r13+16]
 mov [r14+8],rcx
 or [rdx+120],rbx
 add rbp,rcx
 mov rsi,[r13+8]
 mov rdi,r15
 rep movsb
 mov r15,rdi
wjaa_borrowed_copy_next:
 add r13,24
 add r14,16
 shl rbx,1
 dec r12d
 jnz wjaa_borrowed_copy_field
 mov [rdx+208],rbp
 jmp wjaa_allocate_output
wjaa_borrowed_bad_frame:
 movabs rax,0x400000001
 mov [rsp+64],rax
 jmp wjaa_return
.size trnm_worker_journal_append_ack_borrowed_v2,.-trnm_worker_journal_append_ack_borrowed_v2
.section .note.GNU-stack,"",@progbits
