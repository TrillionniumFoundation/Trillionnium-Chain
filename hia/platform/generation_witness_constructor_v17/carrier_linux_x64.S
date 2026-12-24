/* Linux x86-64 SysV owned composition. Canonical bytes and authority-pin
 * decisions execute in the actual HIA v15 and v17 admission cores. PQ seed
 * custody, verifier expansion, signing and verification execute in the
 * existing HIA PQ owned units. This carrier only owns/copies/dispatches.
 */
.intel_syntax noprefix
.text
.equ GW17_MAGIC,0x21315637314f5747
.equ GW17_ADMISSION_MAGIC,0x0031563731415747
.equ GW17_OWNER_BYTES,8352
.equ GW17_BINDING,160
.equ GW17_ADMISSION,131328
.equ GW17_WCN,139688
.equ GW17_REQUEST,139824

.globl trnm_witness_constructor_v17_new
.type trnm_witness_constructor_v17_new,@function
trnm_witness_constructor_v17_new:
 push rbp
 mov rbp,rsp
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
 /* Ownership has now been accepted, on every subsequent return. */
 mov r14d,110
 mov rdi,[rsp+48]
 call trnm_pq_kind@PLT
 cmp rax,2
 jne .Lnew_fail
 mov r14d,100
 cmp QWORD PTR [rsp+8],16
 jb .Lnew_fail
 cmp QWORD PTR [rsp+8],1048576
 ja .Lnew_fail
 mov rax,[rsp]
 test rax,rax
 jz .Lnew_fail
 add rax,[rsp+8]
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
 mov esi,GW17_OWNER_BYTES
 call calloc@PLT
 test rax,rax
 jz .Lnew_fail
 mov rbx,rax
 mov rax,[rsp+48]
 mov [rbx+24],rax
 mov rax,[rsp+56]
 mov [rbx+48],rax
 mov rax,[rsp+64]
 mov [rbx+56],rax
 mov rax,[rsp+72]
 mov [rbx+64],rax
 mov rax,[rsp+80]
 mov [rbx+72],rax
 mov rax,[rsp+88]
 mov [rbx+80],rax
 mov rsi,[rsp+8]
 add rsi,GW17_REQUEST
 mov [rsp+112],rsi
 mov edi,1
 call calloc@PLT
 test rax,rax
 jz .Lnew_fail
 mov r12,rax
 lea rdi,[r12+GW17_REQUEST]
 mov rsi,[rsp]
 mov rdx,[rsp+8]
 call memcpy@PLT
 movabs rax,GW17_ADMISSION_MAGIC
 mov [r12+GW17_ADMISSION],rax
 lea rdi,[r12+GW17_ADMISSION+8]
 mov rsi,[rsp+16]
 mov edx,64
 call memcpy@PLT
 lea rdi,[r12+GW17_ADMISSION+72]
 mov rsi,[rsp+24]
 mov edx,32
 call memcpy@PLT
 lea rdi,[r12+GW17_ADMISSION+104]
 mov rsi,[rsp+32]
 mov edx,32
 call memcpy@PLT
 lea rdi,[r12+GW17_REQUEST]
 mov rsi,[rsp+8]
 lea rdx,[rbx+GW17_BINDING]
 mov ecx,8192
 mov r8,r12
 mov r9d,131328
 call trnm_generation_witness_binding_v15_private@PLT
 test rax,rax
 jnz .Lnew_core_status
 mov rdi,[rbx+24]
 call trnm_pq_key_public_key_id@PLT
 mov r14d,118
 cmp rdx,32
 jne .Lnew_fail
 test rax,rax
 jz .Lnew_fail
 mov rsi,rax
 lea rdi,[r12+GW17_ADMISSION+136]
 mov edx,32
 call memcpy@PLT
 lea rdi,[r12+GW17_ADMISSION+168]
 lea rsi,[rbx+GW17_BINDING]
 mov edx,8192
 call memcpy@PLT
 lea rdi,[r12+GW17_ADMISSION]
 mov esi,8360
 lea rdx,[r12+GW17_WCN]
 mov ecx,132
 mov r8,r12
 mov r9d,131328
 call trnm_witness_constructor_v17_admission_private@PLT
 test rax,rax
 jnz .Lnew_core_status
 /* Actual strict-SPKI, pin and ML-DSA verifier owners, not claimed IDs. */
 lea rdi,[rbx+GW17_BINDING+152+123]
 mov esi,1974
 lea rdx,[r12+GW17_ADMISSION+72]
 call trnm_pq_verifier_from_pinned_spki@PLT
 mov [rbx+32],rdx
 mov r14d,118
 test rax,rax
 jnz .Lnew_fail
 test rdx,rdx
 jz .Lnew_fail
 mov rdi,rdx
 call trnm_pq_kind@PLT
 mov r14d,115
 cmp rax,3
 jne .Lnew_fail
 lea rdi,[rbx+GW17_BINDING+152+2097]
 mov esi,1974
 lea rdx,[r12+GW17_ADMISSION+104]
 call trnm_pq_verifier_from_pinned_spki@PLT
 mov [rbx+40],rdx
 mov r14d,118
 test rax,rax
 jnz .Lnew_fail
 test rdx,rdx
 jz .Lnew_fail
 mov rdi,rdx
 call trnm_pq_kind@PLT
 mov r14d,116
 cmp rax,3
 jne .Lnew_fail
 lea rdi,[r12+GW17_WCN]
 mov esi,132
 lea rdx,[rip+gw17_effect]
 mov rcx,rbx
 mov r8,[rbx+72]
 mov r9,[rbx+80]
 call trnm_witness_request_v16_new@PLT
 mov r14d,117
 test rax,rax
 jz .Lnew_fail
 mov [rbx+16],rax
 movabs rax,GW17_MAGIC
 mov [rbx],rax
 mov rdi,r12
 mov rcx,[rsp+112]
 xor eax,eax
 rep stosb
 mov rdi,r12
 call free@PLT
 xor eax,eax
 mov rdx,rbx
 jmp .Lnew_done
.Lnew_core_status:
 mov r14d,eax
 shr rax,32
 test rax,rax
 jz .Lnew_fail
 mov r14d,106
.Lnew_fail:
 test r12,r12
 jz .Lnew_drop_verifiers
 mov rdi,r12
 mov rcx,[rsp+112]
 xor eax,eax
 rep stosb
 mov rdi,r12
 call free@PLT
.Lnew_drop_verifiers:
 test rbx,rbx
 jz .Lnew_drop_inputs
 mov rdi,[rbx+32]
 call trnm_pq_drop@PLT
 mov rdi,[rbx+40]
 call trnm_pq_drop@PLT
.Lnew_drop_inputs:
 mov rdi,[rsp+48]
 call trnm_pq_drop@PLT
 mov rdi,[rsp+64]
 call QWORD PTR [rsp+72]
 test rbx,rbx
 jz .Lnew_failure_return
 mov rdi,rbx
 mov ecx,GW17_OWNER_BYTES
 xor eax,eax
 rep stosb
 mov rdi,rbx
 call free@PLT
.Lnew_failure_return:
 mov rax,r14
 xor edx,edx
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
.size trnm_witness_constructor_v17_new,.-trnm_witness_constructor_v17_new

.globl trnm_witness_constructor_v17_request
.type trnm_witness_constructor_v17_request,@function
trnm_witness_constructor_v17_request:
 push rbp
 mov rbp,rsp
 push rbx
 push r12
 push r13
 push r14
 push r15
 sub rsp,8
 cld
 mov rbx,rdi
 mov r12,rsi
 mov r13,rdx
 mov r14,rcx
 mov r15,r8
 test rbx,rbx
 jz .Lrequest_100
 movabs rax,GW17_MAGIC
 cmp [rbx],rax
 jne .Lrequest_100
 test r12,r12
 jz .Lrequest_100
 test r14,r14
 jz .Lrequest_102
 cmp r15,72
 jb .Lrequest_102
 mov r10,rbx
 add r10,GW17_OWNER_BYTES
 jc .Lrequest_100
 mov r11,r14
 add r11,72
 jc .Lrequest_100
 cmp r14,r10
 jae .Lrequest_input_range
 cmp r11,rbx
 ja .Lrequest_100
.Lrequest_input_range:
 mov r11,r12
 add r11,r13
 jc .Lrequest_100
 cmp r12,r10
 jae .Lrequest_lock
 cmp r11,rbx
 ja .Lrequest_100
.Lrequest_lock:
 mov eax,1
 xchg rax,[rbx+8]
 test rax,rax
 jnz .Lrequest_107
 mov rdi,[rbx+16]
 mov rsi,r12
 mov rdx,r13
 mov rcx,r14
 mov r8,r15
 call trnm_witness_request_v16_request@PLT
 mov QWORD PTR [rbx+8],0
 jmp .Lrequest_done
.Lrequest_100:
 mov eax,100
 jmp .Lrequest_done
.Lrequest_102:
 mov eax,102
 jmp .Lrequest_done
.Lrequest_107:
 mov eax,107
.Lrequest_done:
 cld
 add rsp,8
 pop r15
 pop r14
 pop r13
 pop r12
 pop rbx
 pop rbp
 ret
.size trnm_witness_constructor_v17_request,.-trnm_witness_constructor_v17_request

.globl trnm_witness_constructor_v17_is_unavailable
.type trnm_witness_constructor_v17_is_unavailable,@function
trnm_witness_constructor_v17_is_unavailable:
 cld
 test rdi,rdi
 jz .Lget_bad
 movabs rax,GW17_MAGIC
 cmp [rdi],rax
 jne .Lget_bad
 cmp QWORD PTR [rdi+8],0
 jne .Lget_bad
 mov rdi,[rdi+16]
 jmp trnm_witness_request_v16_is_unavailable@PLT
.Lget_bad:
 mov eax,107
 ret
.size trnm_witness_constructor_v17_is_unavailable,.-trnm_witness_constructor_v17_is_unavailable

.globl trnm_witness_constructor_v17_binding_id
.type trnm_witness_constructor_v17_binding_id,@function
trnm_witness_constructor_v17_binding_id:
 cld
 test rdi,rdi
 jz .Lview_bad
 movabs rax,GW17_MAGIC
 cmp [rdi],rax
 jne .Lview_bad
 cmp QWORD PTR [rdi+8],0
 jne .Lview_bad
 lea rax,[rdi+GW17_BINDING+24]
 mov edx,64
 ret
.size trnm_witness_constructor_v17_binding_id,.-trnm_witness_constructor_v17_binding_id

.globl trnm_witness_constructor_v17_canonical
.type trnm_witness_constructor_v17_canonical,@function
trnm_witness_constructor_v17_canonical:
 cld
 test rdi,rdi
 jz .Lview_bad
 movabs rax,GW17_MAGIC
 cmp [rdi],rax
 jne .Lview_bad
 cmp QWORD PTR [rdi+8],0
 jne .Lview_bad
 lea rax,[rdi+GW17_BINDING+152]
 mov edx,4071
 ret
.Lview_bad:
 xor eax,eax
 xor edx,edx
 ret
.size trnm_witness_constructor_v17_canonical,.-trnm_witness_constructor_v17_canonical

.globl trnm_witness_constructor_v17_close
.type trnm_witness_constructor_v17_close,@function
trnm_witness_constructor_v17_close:
 push rbx
 push r12
 push r13
 cld
 mov rbx,rdi
 xor r12d,r12d
 test rbx,rbx
 jz .Lclose_bad
 movabs rax,GW17_MAGIC
 cmp [rbx],rax
 jne .Lclose_bad
 mov eax,1
 xchg rax,[rbx+8]
 test rax,rax
 jnz .Lclose_bad
 mov rdi,[rbx+16]
 call trnm_witness_request_v16_close@PLT
 test rax,rax
 jnz .Lclose_retain
 mov QWORD PTR [rbx+16],0
 mov QWORD PTR [rbx],0
 mov rdi,[rbx+24]
 call trnm_pq_drop@PLT
 or r12,rax
 mov rdi,[rbx+32]
 call trnm_pq_drop@PLT
 or r12,rax
 mov rdi,[rbx+40]
 call trnm_pq_drop@PLT
 or r12,rax
 mov rdi,[rbx+56]
 call QWORD PTR [rbx+64]
 mov rdi,rbx
 mov ecx,GW17_OWNER_BYTES
 xor eax,eax
 rep stosb
 mov rdi,rbx
 call free@PLT
 xor eax,eax
 test r12,r12
 jz .Lclose_done
 mov eax,118
 jmp .Lclose_done
.Lclose_retain:
 mov QWORD PTR [rbx+8],0
.Lclose_bad:
 mov eax,107
.Lclose_done:
 cld
 pop r13
 pop r12
 pop rbx
 ret
.size trnm_witness_constructor_v17_close,.-trnm_witness_constructor_v17_close

/* Private v16 effect borrow. Physical code cannot supply signing or
 * verification acceptance: these actions call the actual owned HIA PQ ABI. */
.type gw17_effect,@function
gw17_effect:
 push rbp
 mov rbp,rsp
 push rbx
 push r12
 push r13
 push r14
 push r15
 sub rsp,40
 cld
 mov rbx,rdi
 mov [rsp],rsi
 mov r12,rdx
 mov r13,rcx
 mov r14,r8
 mov r15,r9
 mov QWORD PTR [rsp+8],0
 test rbx,rbx
 jz .Leffect_bad
 movabs rax,GW17_MAGIC
 cmp [rbx],rax
 jne .Leffect_bad
 cmp QWORD PTR [rbx+8],1
 jne .Leffect_bad
 test r12,r12
 jz .Leffect_bad
 test r14,r14
 jz .Leffect_bad
 cmp rsi,3
 je .Leffect_sign
 cmp rsi,5
 je .Leffect_verify
 cmp rsi,1
 je .Leffect_forward
 cmp rsi,2
 je .Leffect_forward
 cmp rsi,4
 jne .Leffect_bad
.Leffect_forward:
 mov rdi,[rbx+56]
 mov rsi,[rsp]
 mov rdx,r12
 mov rcx,r13
 mov r8,r14
 mov r9,r15
 call QWORD PTR [rbx+48]
 jmp .Leffect_done
.Leffect_sign:
 cmp r13,289
 jne .Leffect_bad
 cmp r15,3309
 jb .Leffect_bad
 mov rdi,[rbx+24]
 mov rsi,r12
 mov edx,289
 call trnm_pq_sign_exact_message@PLT
 mov [rsp+8],rdx
 test rax,rax
 jnz .Leffect_drop_bad
 test rdx,rdx
 jz .Leffect_bad
 mov rdi,rdx
 call trnm_pq_kind@PLT
 cmp rax,101
 jne .Leffect_drop_bad
 mov rdi,[rsp+8]
 call trnm_pq_signature_bytes@PLT
 cmp rdx,3309
 jne .Leffect_drop_bad
 test rax,rax
 jz .Leffect_drop_bad
 mov rdi,r14
 mov rsi,rax
 mov edx,3309
 call memcpy@PLT
 mov rdi,[rsp+8]
 call trnm_pq_drop@PLT
 test rax,rax
 jnz .Leffect_bad
 mov eax,3309
 jmp .Leffect_done
.Leffect_verify:
 cmp r13,3523
 jne .Leffect_bad
 cmp r15,8
 jb .Leffect_bad
 mov rdi,[rbx+32]
 mov rsi,r12
 mov edx,214
 lea rcx,[r12+214]
 mov r8d,3309
 call trnm_pq_verify_exact_message@PLT
 mov [rsp+8],rdx
 test rax,rax
 jnz .Leffect_drop_bad
 test rdx,rdx
 jz .Leffect_bad
 mov rdi,rdx
 call trnm_pq_kind@PLT
 mov QWORD PTR [rsp+16],0
 cmp rax,102
 je .Leffect_verified
 cmp rax,255
 jne .Leffect_drop_bad
 mov QWORD PTR [rsp+16],1
.Leffect_verified:
 mov rdi,[rsp+8]
 call trnm_pq_drop@PLT
 test rax,rax
 jnz .Leffect_bad
 mov rax,[rsp+16]
 mov [r14],rax
 mov eax,8
 jmp .Leffect_done
.Leffect_drop_bad:
 mov rdi,[rsp+8]
 call trnm_pq_drop@PLT
.Leffect_bad:
 xor eax,eax
.Leffect_done:
 cld
 add rsp,40
 pop r15
 pop r14
 pop r13
 pop r12
 pop rbx
 pop rbp
 ret
.size gw17_effect,.-gw17_effect
.section .note.GNU-stack,"",@progbits
