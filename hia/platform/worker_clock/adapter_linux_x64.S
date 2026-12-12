/* Reviewed GNU/Linux clock acquisition and ABI, separate from genuine HIA
 * epoch/millisecond conversion. No business conversion is implemented here. */
.intel_syntax noprefix
.text
.globl trnm_worker_now_ms_v1
.type trnm_worker_now_ms_v1,@function
trnm_worker_now_ms_v1:
 test rdi,rdi
 jz wnow_bad_abi
 push rbx
 sub rsp,96
 mov rbx,rdi
 xor eax,eax
 mov ecx,8
 cld
 rep stosq
 movabs rax,0x3130524b4c435757
 mov [rbx],rax
 mov qword ptr [rbx+8],1
 mov qword ptr [rsp],0
 mov qword ptr [rsp+8],0
 xor edi,edi
 mov rsi,rsp
 call clock_gettime@PLT
 test eax,eax
 jnz wnow_os_error
 mov rax,[rsp]
 mov [rbx+24],rax
 mov rax,[rsp+8]
 mov [rbx+32],rax
 mov qword ptr [rbx+8],2
 mov rdi,rsp
 mov esi,16
 lea rdx,[rsp+16]
 mov ecx,16
 lea r8,[rsp+32]
 xor r9d,r9d
 call wnow_millis_hia
 mov [rbx+56],rax
 test rax,rax
 jnz wnow_conversion_error
 mov rax,[rsp+16]
 mov [rbx+40],rax
 mov rax,[rsp+24]
 mov [rbx+48],rax
 mov qword ptr [rbx+8],3
 xor eax,eax
 jmp wnow_return
wnow_os_error:
 call __errno_location@PLT
 mov eax,[rax]
 movabs rdx,0x600000000
 or rax,rdx
 jmp wnow_return
wnow_conversion_error:
 movabs rax,0x700000001
wnow_return:
 mov [rbx+16],rax
 add rsp,96
 pop rbx
 ret
wnow_bad_abi:
 movabs rax,0x400000001
 ret
.size trnm_worker_now_ms_v1,.-trnm_worker_now_ms_v1
.section .note.GNU-stack,"",@progbits
