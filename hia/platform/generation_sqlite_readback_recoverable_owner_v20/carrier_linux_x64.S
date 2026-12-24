/* V20 recoverable composition of the actual V11 readback and V17 owned
 * Witness/PQ owners. Protocol, canonical admission, journal decisions and
 * packet framing remain in their real HIA units. This carrier owns memory,
 * copies borrowed inputs and dispatches only the established private ABIs. */
.intel_syntax noprefix
.text
.equ GC20_MAGIC,0x2131563032524347
.equ GC20_OWNER_BYTES,64

.globl trnm_generation_recoverable_owner_v20_new
.type trnm_generation_recoverable_owner_v20_new,@function
trnm_generation_recoverable_owner_v20_new:
 push rbp
 push rbx
 push r12
 push r13
 push r14
 push r15
 sub rsp,168
 cld
 mov [rsp],rdi
 mov [rsp+8],rsi
 mov [rsp+16],rdx
 mov [rsp+24],rcx
 mov [rsp+32],r8
 mov [rsp+40],r9
 xor ebx,ebx
 xor r12d,r12d
 mov r13,rsi
 xor r15d,r15d
 test r9,r9
 jz .Lnew_descriptor
 mov rax,r9
 add rax,48
 jc .Lnew_descriptor
 cmp QWORD PTR [r9+8],0
 je .Lnew_descriptor
 cmp QWORD PTR [r9+24],0
 je .Lnew_descriptor
 mov rax,[r9]
 mov [rsp+48],rax
 mov rax,[r9+8]
 mov [rsp+56],rax
 mov rax,[r9+16]
 mov [rsp+64],rax
 mov rax,[r9+24]
 mov [rsp+72],rax
 mov rax,[r9+32]
 mov [rsp+80],rax
 mov rax,[r9+40]
 mov [rsp+88],rax
 /* Every subsequent result consumes the actual signer and physical context. */
 mov r14d,100
 cmp r13,16
 jb .Lnew_fail
 cmp r13,1049340
 ja .Lnew_fail
 mov rax,[rsp]
 test rax,rax
 jz .Lnew_fail
 add rax,r13
 jc .Lnew_fail
 mov rax,[rsp+16]
 test rax,rax
 jz .Lnew_fail
 add rax,64
 jc .Lnew_fail
 mov rax,[rsp+24]
 test rax,rax
 jz .Lnew_fail
 add rax,32
 jc .Lnew_fail
 mov rax,[rsp+32]
 test rax,rax
 jz .Lnew_fail
 add rax,32
 jc .Lnew_fail
 mov r14d,111
 mov edi,1
 mov rsi,r13
 call calloc@PLT
 test rax,rax
 jz .Lnew_fail
 mov r12,rax
 mov rdi,r12
 mov rsi,[rsp]
 mov rdx,r13
 call memcpy@PLT
 mov rdi,r12
 mov rsi,r13
 lea rdx,[rsp+96]
 mov ecx,16
 lea r8,[rsp+160]
 xor r9d,r9d
 call trnm_generation_owned_witness_v18_frame@PLT
 test rax,rax
 jnz .Lnew_frame_status
 mov r14d,111
 mov edi,1
 mov esi,GC20_OWNER_BYTES
 call calloc@PLT
 test rax,rax
 jz .Lnew_fail
 mov rbx,rax
 movabs rax,GC20_MAGIC
 mov [rbx],rax
 mov QWORD PTR [rbx+24],1
 mov rax,[rsp+80]
 mov [rbx+32],rax
 mov rax,[rsp+88]
 mov [rbx+40],rax
 mov rax,[rsp+48]
 mov [rsp+112],rax
 mov rax,[rsp+56]
 mov [rsp+120],rax
 mov rax,[rsp+64]
 mov [rsp+128],rax
 mov rax,[rsp+72]
 mov [rsp+136],rax
 lea rax,[rip+gc20_witness_audit]
 mov [rsp+144],rax
 mov [rsp+152],rbx
 mov rax,[rsp+96]
 lea rdi,[r12+rax+16]
 mov rsi,[rsp+104]
 mov rdx,[rsp+16]
 mov rcx,[rsp+24]
 mov r8,[rsp+32]
 lea r9,[rsp+112]
 call trnm_witness_constructor_v17_new@PLT
 cmp rax,199
 je .Lnew_internal_descriptor
 mov r15d,1
 mov r14,rax
 test rax,rax
 jnz .Lnew_fail
 mov [rbx+16],rdx
 mov r14d,118
 test rdx,rdx
 jz .Lnew_fail
 lea rdi,[r12+16]
 mov rsi,[rsp+96]
 lea rdx,[rip+gc20_current_callback]
 mov rcx,rbx
 lea r8,[rip+gc20_readback_audit]
 mov r9,rbx
 call trnm_generation_current_v11_new@PLT
 mov r14d,117
 test rax,rax
 jz .Lnew_fail
 mov [rbx+8],rax
 mov QWORD PTR [rbx+24],0
 mov rdi,r12
 mov rcx,r13
 xor eax,eax
 rep stosb
 mov rdi,r12
 call free@PLT
 xor eax,eax
 mov rdx,rbx
 jmp .Lnew_done
.Lnew_frame_status:
 mov r14,rax
 shr rax,32
 test rax,rax
 jz .Lnew_fail
.Lnew_internal_descriptor:
 mov r14d,106
.Lnew_fail:
 test rbx,rbx
 jz .Lnew_drop_inputs
 mov rdi,[rbx+16]
 test rdi,rdi
 jz .Lnew_drop_inputs
 call trnm_witness_constructor_v17_close@PLT
 /* HIA classifies the exact nested close contract: 0 and118 consumed;
  * every other status retains the callback borrow and a recoverable owner. */
 mov [rsp+96],rax
 lea rdi,[rsp+96]
 mov esi,8
 lea rdx,[rsp+112]
 mov ecx,16
 lea r8,[rsp+160]
 mov r9d,8
 call trnm_generation_recoverable_owner_v20_cleanup@PLT
 test rax,rax
 jnz .Lnew_retain_borrow
 cmp QWORD PTR [rsp+112],0
 jne .Lnew_retain_borrow
 cmp QWORD PTR [rsp+120],0
 jne .Lnew_retain_borrow
.Lnew_nested_consumed:
 mov QWORD PTR [rbx+16],0
.Lnew_drop_inputs:
 test r15,r15
 jnz .Lnew_free_owner
 mov rdi,[rsp+48]
 call trnm_pq_drop@PLT
 mov rdi,[rsp+64]
 call QWORD PTR [rsp+72]
.Lnew_free_owner:
 test rbx,rbx
 jz .Lnew_free_copy
 mov rdi,rbx
 mov ecx,GC20_OWNER_BYTES
 xor eax,eax
 rep stosb
 mov rdi,rbx
 call free@PLT
 jmp .Lnew_free_copy
.Lnew_retain_borrow:
 /* Return reachable cleanup-only ownership. Never free callback storage while
  * the private owner still borrows it, and never disguise retention as118. */
 mov QWORD PTR [rbx+48],1
 mov [rbx+56],r14
 mov QWORD PTR [rbx+24],0
 mov r15d,2
 mov r14d,119
.Lnew_free_copy:
 test r12,r12
 jz .Lnew_error
 mov rdi,r12
 mov rcx,r13
 xor eax,eax
 rep stosb
 mov rdi,r12
 call free@PLT
.Lnew_error:
 mov rax,r14
 xor edx,edx
 cmp r15,2
 jne .Lnew_done
 mov rdx,rbx
 jmp .Lnew_done
.Lnew_descriptor:
 mov eax,199
 xor edx,edx
.Lnew_done:
 cld
 add rsp,168
 pop r15
 pop r14
 pop r13
 pop r12
 pop rbx
 pop rbp
 ret
.size trnm_generation_recoverable_owner_v20_new,.-trnm_generation_recoverable_owner_v20_new

.globl trnm_generation_recoverable_owner_v20_read
.type trnm_generation_recoverable_owner_v20_read,@function
trnm_generation_recoverable_owner_v20_read:
 push rbx
 cld
 mov rbx,rdi
 test rbx,rbx
 jz .Lread_100
 movabs rax,GC20_MAGIC
 cmp [rbx],rax
 jne .Lread_100
 cmp QWORD PTR [rbx+24],0
 jne .Lread_107
 cmp QWORD PTR [rbx+48],0
 jne .Lread_119
 cmp QWORD PTR [rbx+8],0
 je .Lread_100
 cmp QWORD PTR [rbx+16],0
 je .Lread_100
 test rsi,rsi
 jz .Lread_100
 test rdx,rdx
 jz .Lread_102
 mov r10,rbx
 add r10,GC20_OWNER_BYTES
 jc .Lread_100
 mov r11,rsi
 add r11,32
 jc .Lread_100
 cmp rsi,r10
 jae .Lread_output_range
 cmp r11,rbx
 ja .Lread_100
.Lread_output_range:
 mov r11,rdx
 add r11,rcx
 jc .Lread_100
 cmp rdx,r10
 jae .Lread_lock
 cmp r11,rbx
 ja .Lread_100
.Lread_lock:
 mov QWORD PTR [rbx+24],1
 mov rdi,[rbx+8]
 call trnm_generation_current_v11_read@PLT
 mov QWORD PTR [rbx+24],0
 jmp .Lread_done
.Lread_100:
 mov eax,100
 jmp .Lread_done
.Lread_102:
 mov eax,102
 jmp .Lread_done
.Lread_107:
 mov eax,107
 jmp .Lread_done
.Lread_119:
 mov eax,119
.Lread_done:
 cld
 pop rbx
 ret
.size trnm_generation_recoverable_owner_v20_read,.-trnm_generation_recoverable_owner_v20_read

.globl trnm_generation_recoverable_owner_v20_request
.type trnm_generation_recoverable_owner_v20_request,@function
trnm_generation_recoverable_owner_v20_request:
 push rbx
 cld
 mov rbx,rdi
 test rbx,rbx
 jz .Lrequest_100
 movabs rax,GC20_MAGIC
 cmp [rbx],rax
 jne .Lrequest_100
 cmp QWORD PTR [rbx+24],0
 jne .Lrequest_107
 cmp QWORD PTR [rbx+48],0
 jne .Lrequest_119
 cmp QWORD PTR [rbx+16],0
 je .Lrequest_100
 test rsi,rsi
 jz .Lrequest_100
 test rcx,rcx
 jz .Lrequest_102
 cmp r8,72
 jb .Lrequest_102
 mov r10,rbx
 add r10,GC20_OWNER_BYTES
 jc .Lrequest_100
 mov r11,rsi
 add r11,rdx
 jc .Lrequest_100
 cmp rsi,r10
 jae .Lrequest_output_range
 cmp r11,rbx
 ja .Lrequest_100
.Lrequest_output_range:
 mov r11,rcx
 add r11,72
 jc .Lrequest_100
 cmp rcx,r10
 jae .Lrequest_lock
 cmp r11,rbx
 ja .Lrequest_100
.Lrequest_lock:
 mov QWORD PTR [rbx+24],1
 mov rdi,[rbx+16]
 call trnm_witness_constructor_v17_request@PLT
 mov QWORD PTR [rbx+24],0
 jmp .Lrequest_done
.Lrequest_100:
 mov eax,100
 jmp .Lrequest_done
.Lrequest_102:
 mov eax,102
 jmp .Lrequest_done
.Lrequest_107:
 mov eax,107
 jmp .Lrequest_done
.Lrequest_119:
 mov eax,119
.Lrequest_done:
 cld
 pop rbx
 ret
.size trnm_generation_recoverable_owner_v20_request,.-trnm_generation_recoverable_owner_v20_request

.globl trnm_generation_recoverable_owner_v20_is_quarantined
.type trnm_generation_recoverable_owner_v20_is_quarantined,@function
trnm_generation_recoverable_owner_v20_is_quarantined:
 cld
 test rdi,rdi
 jz .Lget_100
 movabs rax,GC20_MAGIC
 cmp [rdi],rax
 jne .Lget_100
 cmp QWORD PTR [rdi+24],0
 jne .Lget_107
 cmp QWORD PTR [rdi+48],0
 jne .Lget_119
 mov rdi,[rdi+8]
 test rdi,rdi
 jz .Lget_100
 jmp trnm_generation_current_v11_is_quarantined@PLT
.size trnm_generation_recoverable_owner_v20_is_quarantined,.-trnm_generation_recoverable_owner_v20_is_quarantined

.globl trnm_generation_recoverable_owner_v20_is_witness_unavailable
.type trnm_generation_recoverable_owner_v20_is_witness_unavailable,@function
trnm_generation_recoverable_owner_v20_is_witness_unavailable:
 cld
 test rdi,rdi
 jz .Lget_100
 movabs rax,GC20_MAGIC
 cmp [rdi],rax
 jne .Lget_100
 cmp QWORD PTR [rdi+24],0
 jne .Lget_107
 cmp QWORD PTR [rdi+48],0
 jne .Lget_119
 mov rdi,[rdi+16]
 test rdi,rdi
 jz .Lget_100
 jmp trnm_witness_constructor_v17_is_unavailable@PLT
.Lget_100:
 mov eax,100
 ret
.Lget_107:
 mov eax,107
 ret
.Lget_119:
 mov eax,119
 ret
.size trnm_generation_recoverable_owner_v20_is_witness_unavailable,.-trnm_generation_recoverable_owner_v20_is_witness_unavailable

/* Observe the retained constructor error without activating a cleanup handle.
 * Normal owners return0; busy/destructor reentry returns107. */
.globl trnm_generation_recoverable_owner_v20_construction_error
.type trnm_generation_recoverable_owner_v20_construction_error,@function
trnm_generation_recoverable_owner_v20_construction_error:
 cld
 test rdi,rdi
 jz .Lget_100
 movabs rax,GC20_MAGIC
 cmp [rdi],rax
 jne .Lget_100
 cmp QWORD PTR [rdi+24],0
 jne .Lget_107
 mov rax,[rdi+56]
 ret
.size trnm_generation_recoverable_owner_v20_construction_error,.-trnm_generation_recoverable_owner_v20_construction_error

.globl trnm_generation_recoverable_owner_v20_close
.type trnm_generation_recoverable_owner_v20_close,@function
trnm_generation_recoverable_owner_v20_close:
 push rbx
 push r12
 push r13
 cld
 mov rbx,rdi
 xor r12d,r12d
 test rbx,rbx
 jz .Lclose_100
 movabs rax,GC20_MAGIC
 cmp [rbx],rax
 jne .Lclose_100
 mov eax,1
 xchg rax,[rbx+24]
 test rax,rax
 jnz .Lclose_107
 mov rdi,[rbx+8]
 test rdi,rdi
 jz .Lclose_witness
 call trnm_generation_current_v11_close@PLT
 test rax,rax
 jnz .Lclose_retain
 mov QWORD PTR [rbx+8],0
.Lclose_witness:
 mov rdi,[rbx+16]
 test rdi,rdi
 jz .Lclose_free
 call trnm_witness_constructor_v17_close@PLT
 test rax,rax
 jz .Lclose_consumed
 cmp rax,118
 jne .Lclose_retain
 mov r12,rax
.Lclose_consumed:
 mov QWORD PTR [rbx+16],0
.Lclose_free:
 mov rdi,rbx
 mov ecx,GC20_OWNER_BYTES
 xor eax,eax
 rep stosb
 mov rdi,rbx
 call free@PLT
 mov rax,r12
 jmp .Lclose_done
.Lclose_retain:
 mov QWORD PTR [rbx+24],0
.Lclose_107:
 mov eax,107
 jmp .Lclose_done
.Lclose_100:
 mov eax,100
.Lclose_done:
 cld
 pop r13
 pop r12
 pop rbx
 ret
.size trnm_generation_recoverable_owner_v20_close,.-trnm_generation_recoverable_owner_v20_close

/* A real Current request on the persistent private V17 owner supplies the
 * unchanged V14 HIA packet adapter. No provider can claim authenticated data. */
.type gc20_current_callback,@function
gc20_current_callback:
 push rbx
 push r12
 push r13
 sub rsp,352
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
 movabs rax,GC20_MAGIC
 cmp [rbx],rax
 jne .Lcallback_zero
 cmp QWORD PTR [rbx+24],1
 jne .Lcallback_zero
 cmp QWORD PTR [rbx+48],0
 jne .Lcallback_zero
 cmp QWORD PTR [rbx+16],0
 je .Lcallback_zero
 mov rdi,rsp
 mov ecx,352
 xor eax,eax
 rep stosb
 mov DWORD PTR [rsp+176],0x31515257
 mov DWORD PTR [rsp+180],1
 mov rdi,[rbx+16]
 lea rsi,[rsp+176]
 mov edx,168
 lea rcx,[rsp+8]
 mov r8d,72
 call trnm_witness_constructor_v17_request@PLT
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
 mov ecx,352
 xor eax,eax
 rep stosb
 mov rax,r13
 cld
 add rsp,352
 pop r13
 pop r12
 pop rbx
 ret
.size gc20_current_callback,.-gc20_current_callback

.type gc20_witness_audit,@function
gc20_witness_audit:
 add rsi,1000
 jmp .Laudit_shared
.size gc20_witness_audit,.-gc20_witness_audit
.type gc20_readback_audit,@function
gc20_readback_audit:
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
.size gc20_readback_audit,.-gc20_readback_audit
.section .note.GNU-stack,"",@progbits
