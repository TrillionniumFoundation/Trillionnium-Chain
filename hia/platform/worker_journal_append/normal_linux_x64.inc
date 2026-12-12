/* Ordinary framed executable, no business parsing in the transport. */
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
 lea rdi,[rip+wja_main]
 call __libc_start_main@PLT
 ud2
.size _start,.-_start

/* Request32: command1, path_length, line_length, reserved0; then raw spans.
 * Response80: WJAPN01, status, complete64-byte diagnostic. */
wja_main:
 SAVE 8488
 mov r12,rdi
 call wja_file_init
 xor r15d,r15d
 xor r14d,r14d
 cmp r12,1
 jne wja_normal_bad
 lea rbx,[rsp+256]
 mov qword ptr [rbx],0
 mov qword ptr [rbx+8],0
wja_normal_request:
 mov rdi,rbx
 mov rsi,rsp
 mov edx,1
 call wja_file_stdin
 test rax,rax
 jz wja_normal_success
 cmp rax,1
 jne wja_normal_bad
 lea rsi,[rsp+1]
 mov edx,31
 call wja_normal_read_exact
 cmp eax,1
 jne wja_normal_bad
 cmp qword ptr [rsp],1
 jne wja_normal_bad
 cmp qword ptr [rsp+24],0
 jne wja_normal_bad
 mov r12,[rsp+8]
 mov r13,[rsp+16]
 test r12,r12
 js wja_normal_resource
 test r13,r13
 js wja_normal_resource
 mov r14,r12
 add r14,r13
 jc wja_normal_resource
 inc r14
 jz wja_normal_resource
 test r14,r14
 js wja_normal_resource
 xor edi,edi
 mov rsi,r14
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 cmp rax,-4095
 jae wja_normal_resource
 mov r15,rax
 mov rsi,r15
 lea rdx,[r14-1]
 call wja_normal_read_exact
 cmp eax,1
 jne wja_normal_bad
 mov rdi,r15
 mov rsi,r12
 lea rdx,[r15+r12]
 mov rcx,r13
 lea r8,[rsp+48]
 call trnm_worker_journal_append_v1
 mov [rsp+40],rax
 call wja_normal_unmap
 test eax,eax
 jnz wja_normal_resource
 movabs rax,0x0031304e50414a57
 mov [rsp+32],rax
 lea rsi,[rsp+32]
 mov edx,80
 call wja_file_stdout
 test rax,rax
 jnz wja_normal_resource
 jmp wja_normal_request
wja_normal_success:
 xor ebp,ebp
 jmp wja_normal_exit
wja_normal_bad:
 mov ebp,64
 jmp wja_normal_exit
wja_normal_resource:
 mov ebp,71
wja_normal_exit:
 call wja_normal_unmap
 test eax,eax
 jz wja_normal_return
 mov ebp,71
wja_normal_return:
 mov eax,ebp
 RESTORE 8488

wja_normal_unmap:
 test r15,r15
 jz wja_normal_unmap_ok
 mov rdi,r15
 mov rsi,r14
 mov eax,11
 syscall
 xor r15d,r15d
 test rax,rax
 jnz wja_normal_unmap_bad
wja_normal_unmap_ok:
 xor eax,eax
 ret
wja_normal_unmap_bad:
 mov eax,1
 ret

wja_normal_read_exact:
 push r12
 push r13
 push r14
 mov r12,rsi
 mov r13,rdx
wja_normal_read_more:
 test r13,r13
 jz wja_normal_read_ok
 mov rdi,rbx
 mov rsi,r12
 mov rdx,r13
 call wja_file_stdin
 cmp rax,-4
 je wja_normal_read_more
 test rax,rax
 jle wja_normal_read_bad
 add r12,rax
 sub r13,rax
 jmp wja_normal_read_more
wja_normal_read_ok:
 mov eax,1
 jmp wja_normal_read_return
wja_normal_read_bad:
 xor eax,eax
wja_normal_read_return:
 pop r14
 pop r13
 pop r12
 ret
