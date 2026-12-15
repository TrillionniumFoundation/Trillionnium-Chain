/* Private composition of the unchanged v11 readback and v13 Current owners.
 * All protocol and journal decisions execute their original HIA units.
 * Packet framing executes the new genuine HIA callback unit.
 * These routines are thread confined and own no writable static state. */
.intel_syntax noprefix
.text
.equ OWNER_MAGIC,0x3431565255434e47
.equ OWNER_BYTES,64

.globl trnm_generation_native_current_v14_new
.type trnm_generation_native_current_v14_new,@function
trnm_generation_native_current_v14_new:
 push rbp
 push rbx
 push r12
 push r13
 push r14
 push r15
 sub rsp,40
 cld
 mov r12,rdi
 mov r13,rsi
 mov [rsp],rdx
 mov [rsp+8],rcx
 mov [rsp+16],r8
 mov [rsp+24],r9
 test r12,r12
 jz .Lnew_null
 test rdx,rdx
 jz .Lnew_null
 cmp r13,16
 jb .Lnew_null
 cmp DWORD PTR [r12],0x34314347
 jne .Lnew_null
 cmp DWORD PTR [r12+8],132
 jne .Lnew_null
 cmp DWORD PTR [r12+12],0
 jne .Lnew_null
 mov r15d,DWORD PTR [r12+4]
 cmp r15,237
 jb .Lnew_null
 cmp r15,748
 ja .Lnew_null
 lea rax,[r15+148]
 cmp r13,rax
 jne .Lnew_null
 mov edi,1
 mov esi,OWNER_BYTES
 call calloc@PLT
 test rax,rax
 jz .Lnew_null
 mov r14,rax
 movabs rax,OWNER_MAGIC
 mov [r14],rax
 mov rax,[rsp+16]
 mov [r14+32],rax
 mov rax,[rsp+24]
 mov [r14+40],rax
 lea rdi,[r12+r15+16]
 mov esi,132
 mov rdx,[rsp]
 mov rcx,[rsp+8]
 lea r8,[rip+.Lwitness_audit]
 mov r9,r14
 call trnm_witness_current_v13_new@PLT
 test rax,rax
 jz .Lnew_free
 mov [r14+16],rax
 lea rdi,[r12+16]
 mov rsi,r15
 lea rdx,[rip+.Lcurrent_callback]
 mov rcx,r14
 lea r8,[rip+.Lreadback_audit]
 mov r9,r14
 call trnm_generation_current_v11_new@PLT
 test rax,rax
 jz .Lnew_close_witness
 mov [r14+8],rax
 mov rax,r14
 jmp .Lnew_return
.Lnew_close_witness:
 mov rdi,[r14+16]
 call trnm_witness_current_v13_close@PLT
 /* A nested close refusal cannot authorize freeing its callback context.
  * This exceptional partial-construction leak is never a successful new. */
 test rax,rax
 jnz .Lnew_null
 mov QWORD PTR [r14+16],0
.Lnew_free:
 mov rdi,r14
 xor eax,eax
 mov ecx,OWNER_BYTES
 rep stosb
 mov rdi,r14
 call free@PLT
.Lnew_null:
 xor eax,eax
.Lnew_return:
 cld
 add rsp,40
 pop r15
 pop r14
 pop r13
 pop r12
 pop rbx
 pop rbp
 ret
.size trnm_generation_native_current_v14_new,.-trnm_generation_native_current_v14_new

.globl trnm_generation_native_current_v14_read
.type trnm_generation_native_current_v14_read,@function
trnm_generation_native_current_v14_read:
 push rbx
 cld
 mov rbx,rdi
 test rbx,rbx
 jz .Lread_100
 movabs rax,OWNER_MAGIC
 cmp [rbx],rax
 jne .Lread_100
 cmp QWORD PTR [rbx+8],0
 je .Lread_100
 cmp QWORD PTR [rbx+16],0
 je .Lread_100
 cmp QWORD PTR [rbx+24],0
 jne .Lread_107
 mov QWORD PTR [rbx+24],1
 mov rdi,[rbx+8]
 call trnm_generation_current_v11_read@PLT
 mov QWORD PTR [rbx+24],0
 jmp .Lread_return
.Lread_100:
 mov eax,100
 jmp .Lread_return
.Lread_107:
 mov eax,107
.Lread_return:
 cld
 pop rbx
 ret
.size trnm_generation_native_current_v14_read,.-trnm_generation_native_current_v14_read

.globl trnm_generation_native_current_v14_is_quarantined
.type trnm_generation_native_current_v14_is_quarantined,@function
trnm_generation_native_current_v14_is_quarantined:
 sub rsp,8
 test rdi,rdi
 jz .Lget_100
 movabs rax,OWNER_MAGIC
 cmp [rdi],rax
 jne .Lget_100
 mov rdi,[rdi+8]
 test rdi,rdi
 jz .Lget_100
 call trnm_generation_current_v11_is_quarantined@PLT
 jmp .Lget_return
.Lget_100:
 mov eax,100
.Lget_return:
 cld
 add rsp,8
 ret
.size trnm_generation_native_current_v14_is_quarantined,.-trnm_generation_native_current_v14_is_quarantined

.globl trnm_generation_native_current_v14_is_witness_unavailable
.type trnm_generation_native_current_v14_is_witness_unavailable,@function
trnm_generation_native_current_v14_is_witness_unavailable:
 sub rsp,8
 test rdi,rdi
 jz .Lwget_100
 movabs rax,OWNER_MAGIC
 cmp [rdi],rax
 jne .Lwget_100
 mov rdi,[rdi+16]
 test rdi,rdi
 jz .Lwget_100
 call trnm_witness_current_v13_is_unavailable@PLT
 jmp .Lwget_return
.Lwget_100:
 mov eax,100
.Lwget_return:
 cld
 add rsp,8
 ret
.size trnm_generation_native_current_v14_is_witness_unavailable,.-trnm_generation_native_current_v14_is_witness_unavailable

.globl trnm_generation_native_current_v14_close
.type trnm_generation_native_current_v14_close,@function
trnm_generation_native_current_v14_close:
 push rbx
 cld
 mov rbx,rdi
 test rbx,rbx
 jz .Lclose_100
 movabs rax,OWNER_MAGIC
 cmp [rbx],rax
 jne .Lclose_100
 cmp QWORD PTR [rbx+24],0
 jne .Lclose_107
 mov rdi,[rbx+8]
 test rdi,rdi
 jz .Lclose_witness
 call trnm_generation_current_v11_close@PLT
 test rax,rax
 jnz .Lclose_return
 mov QWORD PTR [rbx+8],0
.Lclose_witness:
 mov rdi,[rbx+16]
 test rdi,rdi
 jz .Lclose_free
 call trnm_witness_current_v13_close@PLT
 test rax,rax
 jnz .Lclose_return
 mov QWORD PTR [rbx+16],0
.Lclose_free:
 mov rdi,rbx
 mov ecx,OWNER_BYTES
 xor eax,eax
 rep stosb
 mov rdi,rbx
 call free@PLT
 xor eax,eax
 jmp .Lclose_return
.Lclose_100:
 mov eax,100
 jmp .Lclose_return
.Lclose_107:
 mov eax,107
.Lclose_return:
 cld
 pop rbx
 ret
.size trnm_generation_native_current_v14_close,.-trnm_generation_native_current_v14_close

/* One actual v13 operation supplies the new HIA frame adapter. The stack
 * capture is initialized and erased. Only a completed HIA packet is copied
 * into the v11 response buffer; the current call's status is never replaced. */
.type gc14_current_callback,@function
gc14_current_callback:
.Lcurrent_callback:
 push rbx
 push r12
 push r13
 sub rsp,176
 cld
 mov rbx,rdi
 mov r12,rsi
 mov r13,rdx
 test rbx,rbx
 jz .Lcallback_zero
 test r12,r12
 jz .Lcallback_zero
 cmp r13,80
 jne .Lcallback_zero
 movabs rax,OWNER_MAGIC
 cmp [rbx],rax
 jne .Lcallback_zero
 cmp QWORD PTR [rbx+24],1
 jne .Lcallback_zero
 cmp QWORD PTR [rbx+16],0
 je .Lcallback_zero
 mov rdi,rsp
 mov ecx,176
 xor eax,eax
 rep stosb
 mov rdi,[rbx+16]
 lea rsi,[rsp+8]
 mov edx,72
 call trnm_witness_current_v13_current@PLT
 mov [rsp],rax
 mov rdi,rsp
 mov esi,80
 lea rdx,[rsp+80]
 mov ecx,88
 lea r8,[rsp+168]
 xor r9d,r9d
 call trnm_generation_native_current_v14_callback@PLT
 test rax,rax
 jnz .Lcallback_zero
 mov r13,[rsp+80]
 cmp r13,8
 je .Lcallback_publish
 cmp r13,80
 jne .Lcallback_zero
.Lcallback_publish:
 mov rdi,r12
 lea rsi,[rsp+88]
 mov rdx,r13
 call memcpy@PLT
 jmp .Lcallback_clear
.Lcallback_zero:
 xor r13d,r13d
.Lcallback_clear:
 mov rdi,rsp
 mov ecx,176
 xor eax,eax
 rep stosb
 mov rax,r13
 cld
 add rsp,176
 pop r13
 pop r12
 pop rbx
 ret
.size gc14_current_callback,.-gc14_current_callback

/* Read-only observer forwarding. No result or mutable native owner is exposed. */
.type gc14_witness_audit,@function
gc14_witness_audit:
.Lwitness_audit:
 add rsi,1000
 jmp .Laudit_shared
.size gc14_witness_audit,.-gc14_witness_audit
.type gc14_readback_audit,@function
gc14_readback_audit:
.Lreadback_audit:
.Laudit_shared:
 mov rax,[rdi+32]
 test rax,rax
 jz .Laudit_return
 mov rdi,[rdi+40]
 sub rsp,8
 call rax
 add rsp,8
.Laudit_return:
 ret
.size gc14_readback_audit,.-gc14_readback_audit
.section .note.GNU-stack,"",@progbits
