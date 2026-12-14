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
 lea rdi,[rip+wjr_main]
 call __libc_start_main@PLT
 ud2
.size _start,.-_start

/* Request32: command1, path_length, wire_length, reserved0; raw path, typed
 * wire, expected_digest32. Response96: WJRLPN2, status, diagnostic80. */
wjr_main:
 WJR_SAVE 8488
 mov r12,rdi
 call wjr_file_init
 xor r15d,r15d
 xor r14d,r14d
 cmp r12,1
 jne wjr_normal_bad
 lea rbx,[rsp+256]
 mov qword ptr [rbx],0
 mov qword ptr [rbx+8],0
wjr_normal_request:
 mov rdi,rbx
 mov rsi,rsp
 mov edx,1
 call wjr_file_stdin
 test rax,rax
 jz wjr_normal_success
 cmp rax,1
 jne wjr_normal_bad
 lea rsi,[rsp+1]
 mov edx,31
 call wjr_normal_read_exact
 cmp eax,1
 jne wjr_normal_bad
 cmp qword ptr [rsp],1
 jne wjr_normal_bad
 cmp qword ptr [rsp+24],0
 jne wjr_normal_bad
 mov r12,[rsp+8]
 mov r13,[rsp+16]
 test r12,r12
 js wjr_normal_resource
 test r13,r13
 js wjr_normal_resource
 mov r14,r12
 add r14,r13
 jc wjr_normal_resource
 add r14,33
 jc wjr_normal_resource
 test r14,r14
 js wjr_normal_resource
 xor edi,edi
 mov rsi,r14
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 cmp rax,-4095
 jae wjr_normal_resource
 mov r15,rax
 mov rsi,r15
 lea rdx,[r14-1]
 call wjr_normal_read_exact
 cmp eax,1
 jne wjr_normal_bad
 mov rdi,r15
 mov rsi,r12
 lea rdx,[r15+r12]
 mov rcx,r13
 lea r8,[rdx+r13]
 lea r9,[rsp+48]
 /* Use an explicit outgoing stack argument without shifting live spans. */
 lea rax,[rsp+128]
 mov qword ptr [rax],0
 sub rsp,16
 mov [rsp],rax
 call trnm_worker_journal_replace_v2
 add rsp,16
 mov [rsp+40],rax
 mov rdi,[rsp+128]
 test rdi,rdi
 jz wjr_normal_released
 call trnm_worker_journal_replace_utf8_release_v2
 test rax,rax
 jnz wjr_normal_resource
 mov qword ptr [rsp+128],0
wjr_normal_released:
 call wjr_normal_unmap
 test eax,eax
 jnz wjr_normal_resource
 movabs rax,0x00324e504c524a57
 mov [rsp+32],rax
 lea rsi,[rsp+32]
 mov edx,96
 call wjr_file_stdout
 test rax,rax
 jnz wjr_normal_resource
 jmp wjr_normal_request
wjr_normal_success:
 xor ebp,ebp
 jmp wjr_normal_exit
wjr_normal_bad:
 mov ebp,64
 jmp wjr_normal_exit
wjr_normal_resource:
 mov ebp,71
wjr_normal_exit:
 call wjr_normal_unmap
 test eax,eax
 jz wjr_normal_return
 mov ebp,71
wjr_normal_return:
 mov eax,ebp
 WJR_RESTORE 8488

wjr_normal_unmap:
 test r15,r15
 jz wjr_normal_unmap_ok
 mov rdi,r15
 mov rsi,r14
 mov eax,11
 syscall
 xor r15d,r15d
 test rax,rax
 jnz wjr_normal_unmap_bad
wjr_normal_unmap_ok:
 xor eax,eax
 ret
wjr_normal_unmap_bad:
 mov eax,1
 ret

wjr_normal_read_exact:
 push r12
 push r13
 push r14
 mov r12,rsi
 mov r13,rdx
wjr_normal_read_more:
 test r13,r13
 jz wjr_normal_read_ok
 mov rdi,rbx
 mov rsi,r12
 mov rdx,r13
 call wjr_file_stdin
 cmp rax,-4
 je wjr_normal_read_more
 test rax,rax
 jle wjr_normal_read_bad
 add r12,rax
 sub r13,rax
 jmp wjr_normal_read_more
wjr_normal_read_ok:
 mov eax,1
 jmp wjr_normal_read_return
wjr_normal_read_bad:
 xor eax,eax
wjr_normal_read_return:
 pop r14
 pop r13
 pop r12
 ret
