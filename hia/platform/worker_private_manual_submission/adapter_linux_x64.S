/* Complete active append_submission composition. Genuine HIA admits the
 * original typed arguments, prepares both template requests, constructs the
 * complete SubmissionRecord DTO and serializes it. Reviewed platform ISA
 * owns only ABI representation, allocation, sequencing and cleanup. Both
 * templates complete before the original clock call; the complete JSON line
 * precedes the unchanged private manual owner and its original late limits.
 * All three public submission operations share that one singleton/cache.
 */
.intel_syntax noprefix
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
.hidden wpm_context,trnm_worker_now_ms_v1
.hidden wms_prepare_hia,wms_record_hia,wms_template_hia,wms_encode_hia
.section .text
.globl trnm_worker_private_manual_submission_v1
.type trnm_worker_private_manual_submission_v1,@function
trnm_worker_private_manual_submission_v1:
 SAVE 344
 mov [rsp],rdi
 mov [rsp+8],rsi
 mov [rsp+16],rdx
 mov [rsp+24],rcx
 mov [rsp+32],r8
 mov [rsp+40],r9
 mov qword ptr [rsp+48],0
 mov qword ptr [rsp+64],0
 mov qword ptr [rsp+80],0
 mov qword ptr [rsp+96],0
 mov qword ptr [rsp+112],0
 mov qword ptr [rsp+128],0
 mov rbx,r9
 mov rdi,r9
 xor eax,eax
 mov ecx,32
 cld
 rep stosq
 movabs rax,0x31304255534d5057
 mov [rbx],rax
 mov qword ptr [rbx+8],1
 mov qword ptr [rbx+16],1
 lea rax,[rip+wpm_context]
 cmp [rsp],rax
 jne wms_bad_context
 mov rsi,[rsp+32]
 add rsi,72
 jc wms_allocation_overflow
 test rsi,rsi
 js wms_allocation_overflow
 mov [rsp+56],rsi
 call wms_map
 cmp rax,-4095
 jae wms_allocation_errno
 mov [rsp+48],rax
 mov rdi,[rsp+24]
 mov rsi,[rsp+32]
 mov rdx,rax
 mov rcx,[rsp+56]
 lea r8,[rsp+208]
 mov r9d,128
 call wms_prepare_hia
 mov [rbx+56],rax
 test rax,rax
 jz wms_prepared
 cmp rax,100
 je wms_bad_frame
 jmp wms_invariant
wms_prepared:
 mov rdx,[rsp+48]
 movabs rax,0x31304c50544d5057
 cmp [rdx],rax
 jne wms_invariant
 mov rax,[rdx+8]
 mov rcx,[rdx+16]
 cmp rax,48
 jb wms_invariant
 cmp rcx,48
 jb wms_invariant
 mov [rsp+160],rax
 mov [rsp+176],rcx
 add rcx,rax
 jc wms_invariant
 add rcx,24
 jc wms_invariant
 cmp rcx,[rsp+56]
 jne wms_invariant
 lea rdx,[rdx+24]
 mov [rsp+152],rdx
 add rdx,rax
 jc wms_invariant
 mov [rsp+168],rdx
 mov qword ptr [rbx+16],2
 /* Conservative checked capacities, without a semantic string length cap. */
 mov rax,[rsp+160]
 mov ecx,4
 mul rcx
 test rdx,rdx
 jnz wms_allocation_overflow
 add rax,256
 jc wms_allocation_overflow
 test rax,rax
 js wms_allocation_overflow
 mov [rsp+72],rax
 mov rsi,rax
 call wms_map
 cmp rax,-4095
 jae wms_allocation_errno
 mov [rsp+64],rax
 mov rdi,[rsp+152]
 mov rsi,[rsp+160]
 mov rdx,rax
 mov rcx,[rsp+72]
 lea r8,[rsp+208]
 mov r9d,128
 call wms_template_hia
 mov [rbx+56],rax
 test rax,rax
 jnz wms_invariant
 mov rdx,[rsp+64]
 mov rax,[rdx]
 mov rcx,[rsp+72]
 sub rcx,8
 cmp rax,rcx
 ja wms_invariant
 mov [rsp+184],rax
 mov [rbx+32],rax
 mov rax,[rsp+176]
 mov ecx,4
 mul rcx
 test rdx,rdx
 jnz wms_allocation_overflow
 add rax,256
 jc wms_allocation_overflow
 test rax,rax
 js wms_allocation_overflow
 mov [rsp+88],rax
 mov rsi,rax
 call wms_map
 cmp rax,-4095
 jae wms_allocation_errno
 mov [rsp+80],rax
 mov rdi,[rsp+168]
 mov rsi,[rsp+176]
 mov rdx,rax
 mov rcx,[rsp+88]
 lea r8,[rsp+208]
 mov r9d,128
 call wms_template_hia
 mov [rbx+56],rax
 test rax,rax
 jnz wms_invariant
 mov rdx,[rsp+80]
 mov rax,[rdx]
 mov rcx,[rsp+88]
 sub rcx,8
 cmp rax,rcx
 ja wms_invariant
 mov [rsp+192],rax
 mov [rbx+40],rax
 /* The unchanged original now_ms call follows BOTH complete templates. */
 mov qword ptr [rbx+16],3
 lea rdi,[rbx+64]
 call trnm_worker_now_ms_v1
 test rax,rax
 jnz wms_failure
 mov qword ptr [rbx+16],4
 mov rsi,[rsp+32]
 add rsi,32
 jc wms_allocation_overflow
 add rsi,[rsp+184]
 jc wms_allocation_overflow
 add rsi,[rsp+192]
 jc wms_allocation_overflow
 test rsi,rsi
 js wms_allocation_overflow
 mov [rsp+104],rsi
 call wms_map
 cmp rax,-4095
 jae wms_allocation_errno
 mov [rsp+96],rax
 mov rdi,rax
 movabs rax,0x31304345524d5057
 mov [rdi],rax
 mov rsi,[rsp+24]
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
 mov rax,[rsp+184]
 mov [rdi+64],rax
 mov rax,[rsp+192]
 mov [rdi+72],rax
 add rdi,80
 add rsi,48
 mov rcx,[rsp+32]
 sub rcx,48
 rep movsb
 mov rsi,[rsp+64]
 add rsi,8
 mov rcx,[rsp+184]
 rep movsb
 mov rsi,[rsp+80]
 add rsi,8
 mov rcx,[rsp+192]
 rep movsb
 mov rsi,[rsp+104]
 add rsi,176
 jc wms_allocation_overflow
 test rsi,rsi
 js wms_allocation_overflow
 mov [rsp+120],rsi
 call wms_map
 cmp rax,-4095
 jae wms_allocation_errno
 mov [rsp+112],rax
 mov rdi,[rsp+96]
 mov rsi,[rsp+104]
 mov rdx,rax
 mov rcx,[rsp+120]
 lea r8,[rsp+208]
 mov r9d,128
 call wms_record_hia
 mov [rbx+56],rax
 test rax,rax
 jnz wms_invariant
 mov rdx,[rsp+112]
 movabs rax,0x313052474f4c4a57
 cmp [rdx],rax
 jne wms_invariant
 mov rax,[rsp+120]
 cmp [rdx+8],rax
 jne wms_invariant
 mov qword ptr [rbx+16],5
 mov ecx,6
 mul rcx
 test rdx,rdx
 jnz wms_allocation_overflow
 add rax,1024
 jc wms_allocation_overflow
 test rax,rax
 js wms_allocation_overflow
 mov [rsp+136],rax
 mov rsi,rax
 call wms_map
 cmp rax,-4095
 jae wms_allocation_errno
 mov [rsp+128],rax
 mov rdi,[rsp+112]
 mov rsi,[rsp+120]
 mov rdx,rax
 mov rcx,[rsp+136]
 lea r8,[rsp+208]
 mov r9d,128
 call wms_encode_hia
 mov [rbx+56],rax
 test rax,rax
 jnz wms_invariant
 mov rdx,[rsp+128]
 movabs rax,0x31304a474f4c4a57
 cmp [rdx],rax
 jne wms_invariant
 mov rax,[rdx+8]
 mov rcx,[rsp+136]
 sub rcx,16
 cmp rax,rcx
 ja wms_invariant
 mov [rsp+200],rax
 mov [rbx+48],rax
 /* Raw append owns every original file, privacy, size and durability rule. */
 mov qword ptr [rbx+16],6
 mov rdi,[rsp]
 mov rsi,[rsp+8]
 mov rdx,[rsp+16]
 mov rcx,[rsp+128]
 add rcx,16
 mov r8,[rsp+200]
 lea r9,[rbx+128]
 call trnm_worker_private_manual_append_v1
 test rax,rax
 jnz wms_failure
 mov qword ptr [rbx+16],7
 jmp wms_failure
wms_bad_context:
 movabs rax,ABITAG+1
 jmp wms_failure
wms_bad_frame:
 movabs rax,ABITAG+2
 jmp wms_failure
wms_allocation_overflow:
 movabs rax,ALLOCTAG+12
 jmp wms_failure
wms_allocation_errno:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
 jmp wms_failure
wms_invariant:
 movabs rax,INVARIANTTAG+1
wms_failure:
 mov [rsp+144],rax
 mov [rbx+24],rax
 mov rdi,[rsp+128]
 test rdi,rdi
 jz wms_unmap_record
 mov rsi,[rsp+136]
 mov eax,11
 syscall
wms_unmap_record:
 mov rdi,[rsp+112]
 test rdi,rdi
 jz wms_unmap_record_input
 mov rsi,[rsp+120]
 mov eax,11
 syscall
wms_unmap_record_input:
 mov rdi,[rsp+96]
 test rdi,rdi
 jz wms_unmap_reveal
 mov rsi,[rsp+104]
 mov eax,11
 syscall
wms_unmap_reveal:
 mov rdi,[rsp+80]
 test rdi,rdi
 jz wms_unmap_commit
 mov rsi,[rsp+88]
 mov eax,11
 syscall
wms_unmap_commit:
 mov rdi,[rsp+64]
 test rdi,rdi
 jz wms_unmap_prepare
 mov rsi,[rsp+72]
 mov eax,11
 syscall
wms_unmap_prepare:
 mov rdi,[rsp+48]
 test rdi,rdi
 jz wms_return
 mov rsi,[rsp+56]
 mov eax,11
 syscall
wms_return:
 mov rax,[rsp+144]
 RESTORE 344
.size trnm_worker_private_manual_submission_v1,.-trnm_worker_private_manual_submission_v1
.type wms_map,@function
wms_map:
 xor edi,edi
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 ret
.size wms_map,.-wms_map
.section .note.GNU-stack,"",@progbits
