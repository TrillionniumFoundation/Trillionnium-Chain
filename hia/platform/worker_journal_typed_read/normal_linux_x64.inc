/* Ordinary persistent path transport. No business parsing or serializer. */
.globl _start
.hidden _start
.type _start,@function
_start:
 xor ebp,ebp
 mov r9,rdx
 pop rsi
 mov rdx,rsp
 and rsp,-16
 push rax
 push rsp
 xor r8d,r8d
 xor ecx,ecx
 lea rdi,[rip+wjt_main]
 call __libc_start_main@PLT
 ud2
.size _start,.-_start

/* Request32: kind1/2, path_length, reserved0, reserved0, raw Unix path.
 * Response352: WJTRN01,status,kind,blob_bytes, exact320 error. Then blob.
 */
wjt_main:
 SAVE 10248
 mov r12,rdi
 call wjt_file_init
 xor r15d,r15d
 xor r14d,r14d
 mov qword ptr [rsp+416],0
 cmp r12,1
 jne wjt_normal_bad
 lea rbx,[rsp+512]
 mov qword ptr [rbx],0
 mov qword ptr [rbx+8],0
wjt_normal_request:
 mov rdi,rbx
 mov rsi,rsp
 mov edx,1
 call wjt_file_stdin
 test rax,rax
 jz wjt_normal_success
 cmp rax,1
 jne wjt_normal_bad
 lea rsi,[rsp+1]
 mov edx,31
 call wjt_normal_read_exact
 cmp eax,1
 jne wjt_normal_bad
 mov r12,[rsp]
 cmp r12,1
 je wjt_normal_kind
 cmp r12,2
 jne wjt_normal_bad
wjt_normal_kind:
 cmp qword ptr [rsp+16],0
 jne wjt_normal_bad
 cmp qword ptr [rsp+24],0
 jne wjt_normal_bad
 mov r13,[rsp+8]
 test r13,r13
 js wjt_normal_resource
 lea r14,[r13+1]
 test r14,r14
 js wjt_normal_resource
 jz wjt_normal_resource
 mov rdi,r14
 call wjt_allocate
 cmp rax,-4095
 jae wjt_normal_resource
 mov r15,rax
 mov rsi,r15
 mov rdx,r13
 call wjt_normal_read_exact
 cmp eax,1
 jne wjt_normal_bad
 mov rdi,r15
 mov rsi,r13
 lea rdx,[rsp+416]
 lea rcx,[rsp+64]
 cmp r12,1
 jne wjt_normal_ingress
 call trnm_worker_journal_typed_read_ack_v1
 jmp wjt_normal_observed
wjt_normal_ingress:
 call trnm_worker_journal_typed_read_ingress_v1
wjt_normal_observed:
 mov [rsp+40],rax
 call wjt_normal_unmap_path
 test eax,eax
 jnz wjt_normal_resource
 movabs rax,0x0031304e52544a57
 mov [rsp+32],rax
 mov [rsp+48],r12
 mov qword ptr [rsp+56],0
 cmp qword ptr [rsp+40],0
 jne wjt_normal_write_header
 mov rdi,[rsp+416]
 lea rsi,[rsp+400]
 lea rdx,[rsp+408]
 call trnm_worker_journal_typed_read_view_v1
 test rax,rax
 jnz wjt_normal_resource
 mov rax,[rsp+408]
 mov [rsp+56],rax
wjt_normal_write_header:
 lea rsi,[rsp+32]
 mov edx,352
 call wjt_file_stdout
 test rax,rax
 jnz wjt_normal_resource
 cmp qword ptr [rsp+40],0
 jne wjt_normal_request
 mov rsi,[rsp+400]
 mov rdx,[rsp+408]
 call wjt_file_stdout
 test rax,rax
 jnz wjt_normal_resource
 mov rdi,[rsp+416]
 call trnm_worker_journal_typed_read_release_v1
 test rax,rax
 jnz wjt_normal_resource
 mov qword ptr [rsp+416],0
 jmp wjt_normal_request
wjt_normal_success:
 xor ebp,ebp
 jmp wjt_normal_exit
wjt_normal_bad:
 mov ebp,64
 jmp wjt_normal_exit
wjt_normal_resource:
 mov ebp,71
wjt_normal_exit:
 call wjt_normal_unmap_path
 test eax,eax
 jz wjt_normal_free_owner
 mov ebp,71
wjt_normal_free_owner:
 mov rdi,[rsp+416]
 test rdi,rdi
 jz wjt_normal_return
 call trnm_worker_journal_typed_read_release_v1
 test rax,rax
 jz wjt_normal_return
 mov ebp,71
wjt_normal_return:
 mov eax,ebp
 RESTORE 10248

wjt_normal_unmap_path:
 test r15,r15
 jz wjt_normal_unmap_ok
 mov rdi,r15
 mov rsi,r14
 mov eax,11
 syscall
 xor r15d,r15d
 test rax,rax
 jnz wjt_normal_unmap_bad
wjt_normal_unmap_ok:
 xor eax,eax
 ret
wjt_normal_unmap_bad:
 mov eax,1
 ret

wjt_normal_read_exact:
 push r12
 push r13
 push r14
 mov r12,rsi
 mov r13,rdx
wjt_normal_read_more:
 test r13,r13
 jz wjt_normal_read_ok
 mov rdi,rbx
 mov rsi,r12
 mov rdx,r13
 call wjt_file_stdin
 cmp rax,-4
 je wjt_normal_read_more
 test rax,rax
 jle wjt_normal_read_bad
 add r12,rax
 sub r13,rax
 jmp wjt_normal_read_more
wjt_normal_read_ok:
 mov eax,1
 jmp wjt_normal_read_return
wjt_normal_read_bad:
 xor eax,eax
wjt_normal_read_return:
 pop r14
 pop r13
 pop r12
 ret
