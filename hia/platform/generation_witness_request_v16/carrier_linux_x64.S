/* Fixed Linux x86-64 SysV owner. No business decisions or cryptography here.
 * Header64, HIA state16384, HIA work4096, request4096, response4096.
 * Total28736. The private HIA owner alone selects every physical action.
 */
.intel_syntax noprefix
.text
.equ OWNER_BYTES,28736
.equ STATE,64
.equ WORK,16448
.equ REQUEST,20544
.equ RESPONSE,24640
.equ MAGIC,0x31363152574e5254

.globl trnm_witness_request_v16_new
.type trnm_witness_request_v16_new,@function
trnm_witness_request_v16_new:
 push rbp
 mov rbp,rsp
 push rbx
 push r12
 push r13
 push r14
 push r15
 sub rsp,72
 cld
 test rdi,rdi
 jz .Lnew_bad
 cmp rsi,132
 jne .Lnew_bad
 test rdx,rdx
 jz .Lnew_bad
 mov rax,rdi
 add rax,132
 jc .Lnew_bad
 mov [rsp],rdi
 mov [rsp+8],rsi
 mov [rsp+16],rdx
 mov [rsp+24],rcx
 mov [rsp+32],r8
 mov [rsp+40],r9
 mov edi,1
 mov esi,OWNER_BYTES
 call calloc@PLT
 test rax,rax
 jz .Lnew_bad
 mov rbx,rax
 lea rdi,[rbx+REQUEST]
 mov rsi,[rsp]
 mov edx,132
 call memcpy@PLT
 lea rdi,[rbx+REQUEST]
 mov esi,132
 lea rdx,[rbx+STATE]
 mov ecx,16384
 lea r8,[rbx+WORK]
 mov r9d,4096
 call trnm_generation_witness_request_v16_step@PLT
 test rax,rax
 jnz .Lnew_erase
 cmp QWORD PTR [rbx+64],0
 jne .Lnew_erase
 cmp QWORD PTR [rbx+88],0
 jne .Lnew_erase
 cmp QWORD PTR [rbx+96],0
 jne .Lnew_erase
 cmp QWORD PTR [rbx+104],0
 jne .Lnew_erase
 cmp QWORD PTR [rbx+112],1
 jne .Lnew_erase
 cmp QWORD PTR [rbx+120],0
 jne .Lnew_erase
 movabs rax,MAGIC
 mov [rbx],rax
 mov rax,[rsp+16]
 mov [rbx+8],rax
 mov rax,[rsp+24]
 mov [rbx+16],rax
 mov rax,[rsp+32]
 mov [rbx+24],rax
 mov rax,[rsp+40]
 mov [rbx+32],rax
 lea rdi,[rbx+WORK]
 mov ecx,12288
 xor eax,eax
 rep stosb
 mov rax,rbx
 jmp .Lnew_done
.Lnew_erase:
 mov rdi,rbx
 mov ecx,OWNER_BYTES
 xor eax,eax
 rep stosb
 mov rdi,rbx
 call free@PLT
.Lnew_bad:
 xor eax,eax
.Lnew_done:
 cld
 add rsp,72
 pop r15
 pop r14
 pop r13
 pop r12
 pop rbx
 pop rbp
 ret
.size trnm_witness_request_v16_new,.-trnm_witness_request_v16_new

.globl trnm_witness_request_v16_is_unavailable
.type trnm_witness_request_v16_is_unavailable,@function
trnm_witness_request_v16_is_unavailable:
 cld
 test rdi,rdi
 jz .Lget_bad
 movabs rax,MAGIC
 cmp [rdi],rax
 jne .Lget_bad
 mov rax,[rdi+104]
 ret
.Lget_bad:
 mov eax,107
 ret
.size trnm_witness_request_v16_is_unavailable,.-trnm_witness_request_v16_is_unavailable

.globl trnm_witness_request_v16_close
.type trnm_witness_request_v16_close,@function
trnm_witness_request_v16_close:
 push rbx
 cld
 mov rbx,rdi
 test rbx,rbx
 jz .Lclose_bad
 movabs rax,MAGIC
 cmp [rbx],rax
 jne .Lclose_bad
 mov eax,1
 xchg rax,[rbx+40]
 test rax,rax
 jnz .Lclose_bad
 mov rdi,rbx
 mov ecx,OWNER_BYTES
 xor eax,eax
 rep stosb
 mov rdi,rbx
 call free@PLT
 xor eax,eax
 jmp .Lclose_done
.Lclose_bad:
 mov eax,107
.Lclose_done:
 cld
 pop rbx
 ret
.size trnm_witness_request_v16_close,.-trnm_witness_request_v16_close

.globl trnm_witness_request_v16_request
.type trnm_witness_request_v16_request,@function
trnm_witness_request_v16_request:
 push rbp
 mov rbp,rsp
 push rbx
 push r12
 push r13
 push r14
 push r15
 sub rsp,72
 cld
 mov rbx,rdi
 mov r12,rcx
 mov r13,r8
 mov [rsp+64],rsi
 test rbx,rbx
 jz .Lcur_100
 test rsi,rsi
 jz .Lcur_100
 cmp rdx,168
 jne .Lcur_100
 test r12,r12
 jz .Lcur_102
 cmp r13,72
 jb .Lcur_102
 movabs rax,MAGIC
 cmp [rbx],rax
 jne .Lcur_100
 cmp QWORD PTR [rbx+112],1
 jne .Lcur_107
 mov r15,r12
 add r15,72
 jc .Lcur_100
 mov rax,rbx
 add rax,OWNER_BYTES
 jc .Lcur_100
 cmp r12,rax
 jae .Lcur_range_ok
 cmp r15,rbx
 jbe .Lcur_range_ok
 jmp .Lcur_100
.Lcur_range_ok:
 mov rdi,[rsp+64]
 mov r15,rdi
 add r15,168
 jc .Lcur_100
 cmp rdi,rax
 jae .Lcur_input_ok
 cmp r15,rbx
 jbe .Lcur_input_ok
 jmp .Lcur_100
.Lcur_input_ok:
 mov eax,1
 xchg rax,[rbx+40]
 test rax,rax
 jnz .Lcur_107
 lea rdi,[rbx+REQUEST]
 mov rsi,[rsp+64]
 mov edx,168
 call memcpy@PLT
 lea rax,[rbx+REQUEST]
 mov [rsp],rax
 mov QWORD PTR [rsp+8],168
 mov QWORD PTR [rsp+32],0
 mov r14d,9
.Lcur_step:
 test r14,r14
 jz .Lcur_mechanical
 dec r14
 mov rdi,rbx
 mov esi,10
 mov rdx,[rsp]
 mov rcx,[rsp+8]
 call wr16_audit_borrow
 mov rdi,[rsp]
 mov rsi,[rsp+8]
 lea rdx,[rbx+STATE]
 mov ecx,16384
 lea r8,[rbx+WORK]
 mov r9d,4096
 call trnm_generation_witness_request_v16_step@PLT
 mov [rsp+48],rax
 mov rdx,rax
 shr rdx,32
 jnz .Lcur_mechanical
 mov rdi,rbx
 mov esi,11
 mov rdx,[rsp]
 mov rcx,[rsp+8]
 call wr16_audit_borrow
 mov rax,[rsp+48]
 cmp rax,198
 je .Lcur_pending
 cmp QWORD PTR [rbx+64],0
 jne .Lcur_mechanical
 cmp [rbx+96],rax
 jne .Lcur_mechanical
 test rax,rax
 jnz .Lcur_refusal
 cmp r14,1
 ja .Lcur_mechanical
 cmp QWORD PTR [rbx+88],72
 jne .Lcur_mechanical
 cmp QWORD PTR [rbx+104],0
 jne .Lcur_mechanical
 cmp QWORD PTR [rbx+120],1
 jne .Lcur_mechanical
 jmp .Lcur_retire
.Lcur_refusal:
 cmp QWORD PTR [rbx+88],0
 jne .Lcur_mechanical
 jmp .Lcur_retire
.Lcur_pending:
 cmp QWORD PTR [rbx+88],0
 jne .Lcur_mechanical
 cmp QWORD PTR [rbx+96],198
 jne .Lcur_mechanical
 mov r15,[rbx+64]
 mov eax,9
 sub rax,r14
 cmp r15,rax
 jne .Lcur_mechanical
 cmp r15,1
 jb .Lcur_mechanical
 cmp r15,8
 ja .Lcur_mechanical
 mov [rsp+56],r15
 mov rax,[rbx+72]
 mov [rsp+16],rax
 mov rdx,[rbx+80]
 mov [rsp+24],rdx
 cmp rdx,4096
 ja .Lcur_mechanical
 cmp r15,3
 je .Lcur_entropy
 cmp r15,4
 je .Lcur_sign
 cmp r15,6
 je .Lcur_transport
 cmp r15,7
 je .Lcur_verify
 cmp rax,1
 jne .Lcur_mechanical
 test rdx,rdx
 jnz .Lcur_mechanical
 jmp .Lcur_effect
.Lcur_entropy:
 cmp rax,2
 jne .Lcur_mechanical
 test rdx,rdx
 jnz .Lcur_mechanical
 jmp .Lcur_effect
.Lcur_sign:
 cmp rax,3
 jne .Lcur_mechanical
 cmp rdx,289
 jne .Lcur_mechanical
 jmp .Lcur_effect
.Lcur_transport:
 cmp rax,4
 jne .Lcur_mechanical
 cmp rdx,3562
 jne .Lcur_mechanical
 jmp .Lcur_effect
.Lcur_verify:
 cmp rax,5
 jne .Lcur_mechanical
 cmp rdx,3523
 jne .Lcur_mechanical
.Lcur_effect:
 mov QWORD PTR [rsp+32],0
 lea rdi,[rbx+REQUEST]
 lea rsi,[rbx+STATE+8192]
 mov rdx,[rsp+24]
 call memcpy@PLT
 lea rdi,[rbx+RESPONSE]
 xor esi,esi
 mov edx,4096
 call memset@PLT
 mov rdi,rbx
 mov esi,20
 lea rdx,[rbx+REQUEST]
 mov rcx,[rsp+24]
 call wr16_audit_borrow
 mov rdi,[rbx+16]
 mov rsi,[rsp+16]
 lea rdx,[rbx+REQUEST]
 mov rcx,[rsp+24]
 lea r8,[rbx+RESPONSE]
 mov r9d,4096
 mov rax,[rbx+8]
 call rax
 mov [rsp+8],rax
 cmp QWORD PTR [rsp+16],4
 jne .Lcur_called
 mov QWORD PTR [rsp+32],4
.Lcur_called:
 cmp rax,4096
 ja .Lcur_mechanical
 mov rdi,rbx
 mov esi,21
 lea rdx,[rbx+RESPONSE]
 mov rcx,[rsp+8]
 call wr16_audit_borrow
 lea rax,[rbx+RESPONSE]
 mov [rsp],rax
 jmp .Lcur_step

/* One bounded internal mechanical-error continuation. The sole flag4
 * records a transport callback that actually returned, never authorization. */
.Lcur_mechanical:
 mov DWORD PTR [rbx+REQUEST],0x31454357
 mov rax,[rsp+32]
 mov QWORD PTR [rbx+REQUEST+4],rax
 lea rdi,[rbx+REQUEST]
 mov esi,12
 lea rdx,[rbx+STATE]
 mov ecx,16384
 lea r8,[rbx+WORK]
 mov r9d,4096
 call trnm_generation_witness_request_v16_step@PLT
 mov QWORD PTR [rsp+48],107
.Lcur_retire:
 mov rdi,rbx
 mov esi,30
 lea rdx,[rbx+STATE+256]
 xor ecx,ecx
 cmp QWORD PTR [rsp+48],0
 jne .Lcur_final_audit
 mov ecx,72
.Lcur_final_audit:
 call wr16_audit_borrow
 lea rdi,[rbx+STATE+328]
 mov ecx,16056
 xor eax,eax
 rep stosb
 lea rdi,[rbx+WORK]
 mov ecx,12288
 xor eax,eax
 rep stosb
 cmp QWORD PTR [rsp+48],0
 jne .Lcur_unlock
 mov rdi,r12
 lea rsi,[rbx+STATE+256]
 mov edx,72
 call memcpy@PLT
.Lcur_unlock:
 mov QWORD PTR [rbx+40],0
 mov rax,[rsp+48]
 jmp .Lcur_return
.Lcur_100:
 mov eax,100
 jmp .Lcur_return
.Lcur_102:
 mov eax,102
 jmp .Lcur_return
.Lcur_107:
 mov eax,107
.Lcur_return:
 cld
 add rsp,72
 pop r15
 pop r14
 pop r13
 pop r12
 pop rbx
 pop rbp
 ret
.size trnm_witness_request_v16_request,.-trnm_witness_request_v16_request

/* Trusted read-only void observer; all business results remain in HIA. */
.type wr16_audit_borrow,@function
wr16_audit_borrow:
 mov rax,[rdi+24]
 test rax,rax
 jz .Laudit_done
 sub rsp,8
 lea r8,[rdi+STATE]
 mov r9d,16384
 mov rdi,[rdi+32]
 call rax
 add rsp,8
.Laudit_done:
 ret
.size wr16_audit_borrow,.-wr16_audit_borrow
.section .note.GNU-stack,"",@progbits
