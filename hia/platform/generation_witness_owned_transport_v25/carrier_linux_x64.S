/* Linux x86-64 SysV. Own/copy/dispatch only. V23 HIA classifies physical
 * descriptors; frozen V16 authenticates; V25 HIA reconciles terminal results.
 * No writable static data, host crypto, protocol mutation or deadline reset. */
.intel_syntax noprefix
.text
.equ WT25_MAGIC,0x2131563532544f57
.equ WT25_BYTES,16384
.equ WT25_DIAGNOSTIC,160
.equ WT25_REQUEST,320
.equ WT25_CHECKPOINT,496
.equ WT25_DESCRIPTOR,576
.equ WT25_FRAME,640
.equ WT25_DECISION,4224
.equ WT25_TERMINAL,7808
.equ WT25_OUTPUT,8064
.equ WT25_WORK,8320

.globl trnm_witness_owned_transport_v25_new
.type trnm_witness_owned_transport_v25_new,@function
trnm_witness_owned_transport_v25_new:
 push rbp
 mov rbp,rsp
 push rbx
 push r12
 push r13
 push r14
 push r15
 sub rsp,152
 cld
 mov [rsp],rdi
 mov [rsp+8],rsi
 mov [rsp+16],rdx
 mov [rsp+24],rcx
 mov [rsp+32],r8
 test r9,r9
 jz .Lnew_199
 mov rax,r9
 add rax,56
 jc .Lnew_199
 cmp QWORD PTR [r9+8],0
 je .Lnew_199
 cmp QWORD PTR [r9+16],0
 je .Lnew_199
 cmp QWORD PTR [r9+32],0
 je .Lnew_199
 lea rdi,[rsp+40]
 mov rsi,r9
 mov ecx,56
 rep movsb
 /* Valid descriptor ownership is accepted, including allocation failure. */
 mov edi,1
 mov esi,WT25_BYTES
 call calloc@PLT
 test rax,rax
 jz .Lnew_nomemory
 mov rbx,rax
 mov rax,[rsp+48]
 mov [rbx+24],rax
 mov rax,[rsp+56]
 mov [rbx+32],rax
 mov rax,[rsp+64]
 mov [rbx+40],rax
 mov rax,[rsp+72]
 mov [rbx+48],rax
 mov rax,[rsp+80]
 mov [rbx+56],rax
 mov rax,[rsp+88]
 mov [rbx+64],rax
 movabs rax,WT25_MAGIC
 mov [rbx],rax
 mov QWORD PTR [rbx+8],1
 mov rax,[rsp+40]
 mov [rsp+96],rax
 lea rax,[rip+wt25_effect]
 mov [rsp+104],rax
 mov [rsp+112],rbx
 lea rax,[rip+wt25_release]
 mov [rsp+120],rax
 mov rax,[rsp+80]
 mov [rsp+128],rax
 mov rax,[rsp+88]
 mov [rsp+136],rax
 mov rdi,[rsp]
 mov rsi,[rsp+8]
 mov rdx,[rsp+16]
 mov rcx,[rsp+24]
 mov r8,[rsp+32]
 lea r9,[rsp+96]
 call trnm_witness_constructor_v17_new@PLT
 mov r12,rax
 test rax,rax
 jnz .Lnew_free
 mov [rbx+16],rdx
 mov QWORD PTR [rbx+8],0
 xor eax,eax
 mov rdx,rbx
 jmp .Lnew_done
.Lnew_free:
 mov rdi,rbx
 mov ecx,WT25_BYTES
 xor eax,eax
 rep stosb
 mov rdi,rbx
 call free@PLT
 mov rax,r12
 xor edx,edx
 jmp .Lnew_done
.Lnew_nomemory:
 mov rdi,[rsp+40]
 call trnm_pq_drop@PLT
 mov rdi,[rsp+64]
 call QWORD PTR [rsp+72]
 mov eax,111
 xor edx,edx
 jmp .Lnew_done
.Lnew_199:
 mov eax,199
 xor edx,edx
.Lnew_done:
 cld
 add rsp,152
 pop r15
 pop r14
 pop r13
 pop r12
 pop rbx
 pop rbp
 ret
.size trnm_witness_owned_transport_v25_new,.-trnm_witness_owned_transport_v25_new

.type wt25_release,@function
wt25_release:
 push rbx
 cld
 mov rbx,rdi
 cmp QWORD PTR [rbx+72],0
 jne .Lrelease_done
 mov QWORD PTR [rbx+72],1
 mov rdi,[rbx+40]
 call QWORD PTR [rbx+48]
.Lrelease_done:
 cld
 pop rbx
 ret
.size wt25_release,.-wt25_release

.type wt25_audit,@function
wt25_audit:
 cld
 mov rax,[rdi+56]
 test rax,rax
 jz .Laudit_done
 mov rdi,[rdi+64]
 jmp rax
.Laudit_done:
 ret
.size wt25_audit,.-wt25_audit

.globl trnm_witness_owned_transport_v25_request
.type trnm_witness_owned_transport_v25_request,@function
trnm_witness_owned_transport_v25_request:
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
 movabs rax,WT25_MAGIC
 cmp [rbx],rax
 jne .Lrequest_100
 test r12,r12
 jz .Lrequest_100
 test r14,r14
 jz .Lrequest_102
 cmp r15,72
 jb .Lrequest_102
 cmp r13,168
 jne .Lrequest_100
 mov r10,rbx
 add r10,WT25_BYTES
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
 cmp QWORD PTR [rbx+136],0
 jne .Lrequest_fatal
 /* Copy caller bytes before the first callback. All mutable frames private. */
 lea rdi,[rbx+WT25_REQUEST]
 mov ecx,WT25_BYTES-WT25_REQUEST
 xor eax,eax
 rep stosb
 lea rdi,[rbx+WT25_REQUEST]
 mov rsi,r12
 mov ecx,168
 rep movsb
 mov eax,[rbx+WT25_REQUEST+4]
 mov [rbx+96],rax
 mov QWORD PTR [rbx+104],0
 mov QWORD PTR [rbx+112],0
 mov QWORD PTR [rbx+120],0
 mov rdi,[rbx+16]
 call trnm_witness_constructor_v17_is_unavailable@PLT
 mov [rbx+128],rax
 cmp rax,1
 ja .Lrequest_fatal
 mov rdi,[rbx+16]
 lea rsi,[rbx+WT25_REQUEST]
 mov edx,168
 lea rcx,[rbx+WT25_CHECKPOINT]
 mov r8d,72
 call trnm_witness_constructor_v17_request@PLT
 mov r12,rax
 mov rdi,[rbx+16]
 call trnm_witness_constructor_v17_is_unavailable@PLT
 movabs rdx,0x0031563532544657
 mov [rbx+WT25_TERMINAL],rdx
 mov rdx,[rbx+96]
 mov [rbx+WT25_TERMINAL+8],rdx
 mov rdx,[rbx+128]
 mov [rbx+WT25_TERMINAL+16],rdx
 mov rdx,[rbx+88]
 mov [rbx+WT25_TERMINAL+24],rdx
 mov rdx,[rbx+104]
 mov [rbx+WT25_TERMINAL+32],rdx
 mov rdx,[rbx+112]
 mov [rbx+WT25_TERMINAL+40],rdx
 mov [rbx+WT25_TERMINAL+48],r12
 mov [rbx+WT25_TERMINAL+56],rax
 lea rdi,[rbx+WT25_TERMINAL+64]
 lea rsi,[rbx+WT25_DECISION]
 mov ecx,80
 rep movsb
 lea rdi,[rbx+WT25_TERMINAL+144]
 lea rsi,[rbx+WT25_CHECKPOINT]
 mov ecx,72
 rep movsb
 mov rax,[rbx+120]
 mov [rbx+WT25_TERMINAL+216],rax
 mov rdi,rbx
 mov esi,250
 lea rdx,[rbx+WT25_TERMINAL]
 mov ecx,224
 lea r8,[rbx+WT25_OUTPUT]
 mov r9d,192
 call wt25_audit
 lea rdi,[rbx+WT25_TERMINAL]
 mov esi,224
 lea rdx,[rbx+WT25_OUTPUT]
 mov ecx,192
 lea r8,[rbx+WT25_WORK]
 mov r9d,64
 call trnm_witness_owned_transport_v25_terminal_private@PLT
 mov r12,rax
 mov rdi,rbx
 mov esi,251
 lea rdx,[rbx+WT25_TERMINAL]
 mov ecx,224
 lea r8,[rbx+WT25_OUTPUT]
 mov r9d,192
 call wt25_audit
 /* HIA publishes the flags, diagnostic and sole authenticated checkpoint. */
 cmp [rbx+WT25_OUTPUT],r12
 jne .Lrequest_fatal
 cmp QWORD PTR [rbx+WT25_OUTPUT+8],1
 ja .Lrequest_fatal
 cmp QWORD PTR [rbx+WT25_OUTPUT+16],1
 ja .Lrequest_fatal
 cmp QWORD PTR [rbx+WT25_OUTPUT+184],1
 ja .Lrequest_fatal
 mov rax,[rbx+WT25_OUTPUT+8]
 mov [rbx+80],rax
 mov rax,[rbx+WT25_OUTPUT+16]
 mov [rbx+88],rax
 mov rax,[rbx+WT25_OUTPUT+184]
 mov [rbx+136],rax
 lea rdi,[rbx+WT25_DIAGNOSTIC]
 lea rsi,[rbx+WT25_OUTPUT]
 mov ecx,112
 rep movsb
 inc QWORD PTR [rbx+144]
 test r12,r12
 jnz .Lrequest_wipe
 mov rdi,r14
 lea rsi,[rbx+WT25_OUTPUT+112]
 mov ecx,72
 rep movsb
.Lrequest_wipe:
 lea rdi,[rbx+WT25_REQUEST]
 mov ecx,WT25_BYTES-WT25_REQUEST
 xor eax,eax
 rep stosb
 mov QWORD PTR [rbx+8],0
 mov rax,r12
 jmp .Lrequest_done
.Lrequest_fatal:
 mov QWORD PTR [rbx+80],1
 mov QWORD PTR [rbx+136],1
 mov r12d,107
 jmp .Lrequest_wipe
.Lrequest_107:
 mov eax,107
 jmp .Lrequest_done
.Lrequest_100:
 mov eax,100
 jmp .Lrequest_done
.Lrequest_102:
 mov eax,102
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
.size trnm_witness_owned_transport_v25_request,.-trnm_witness_owned_transport_v25_request

.type wt25_effect,@function
wt25_effect:
 push rbp
 mov rbp,rsp
 push rbx
 push r12
 push r13
 push r14
 push r15
 sub rsp,24
 cld
 mov rbx,rdi
 mov r12,rdx
 mov r13,rcx
 mov r14,r8
 mov r15,r9
 test rbx,rbx
 jz .Leffect_bad
 movabs rax,WT25_MAGIC
 cmp [rbx],rax
 jne .Leffect_bad
 cmp QWORD PTR [rbx+8],1
 jne .Leffect_bad
 cmp rsi,1
 je .Leffect_local
 cmp rsi,2
 je .Leffect_local
 cmp rsi,4
 jne .Leffect_bad
 cmp r13,3562
 jne .Leffect_bad
 cmp r15,3481
 jb .Leffect_bad
 test r12,r12
 jz .Leffect_bad
 test r14,r14
 jz .Leffect_bad
 cmp QWORD PTR [rbx+104],0
 jne .Leffect_bad
 movabs rax,0x0031563332525057
 mov [rbx+WT25_FRAME],rax
 mov rax,[rbx+96]
 mov [rbx+WT25_FRAME+8],rax
 mov rax,[rbx+128]
 mov [rbx+WT25_FRAME+16],rax
 mov QWORD PTR [rbx+WT25_FRAME+24],1
 mov rax,[r12]
 mov [rbx+WT25_FRAME+32],rax
 mov QWORD PTR [rbx+WT25_DESCRIPTOR],255
 /* Real typed callback entry is latched by this owner, not by its result. */
 mov QWORD PTR [rbx+104],1
 lea rax,[rbx+WT25_DESCRIPTOR]
 mov [rsp],rax
 mov rdi,[rbx+40]
 lea rsi,[r12+8]
 mov edx,3554
 mov rcx,[rbx+WT25_FRAME+32]
 lea r8,[rbx+WT25_FRAME+96]
 mov r9d,3481
 call QWORD PTR [rbx+32]
 cld
 mov rax,[rbx+WT25_DESCRIPTOR+40]
 mov [rbx+WT25_FRAME+40],rax
 mov rax,[rbx+WT25_DESCRIPTOR]
 mov [rbx+WT25_FRAME+48],rax
 mov rax,[rbx+WT25_DESCRIPTOR+8]
 mov [rbx+WT25_FRAME+56],rax
 mov rax,[rbx+WT25_DESCRIPTOR+16]
 mov [rbx+WT25_FRAME+64],rax
 mov rax,[rbx+WT25_DESCRIPTOR+24]
 mov [rbx+WT25_FRAME+72],rax
 mov rax,[rbx+WT25_DESCRIPTOR+32]
 mov [rbx+WT25_FRAME+80],rax
 /* Bound the live span. V23 still sees the original unbounded count and
  * rejects a disagreement. This clamp grants no semantic validity. */
 mov edx,3481
 cmp rax,rdx
 cmova rax,rdx
 mov [rbx+WT25_FRAME+88],rax
 lea r13,[rax+96]
 mov rdi,rbx
 mov esi,230
 lea rdx,[rbx+WT25_FRAME]
 mov rcx,r13
 lea r8,[rbx+WT25_DECISION]
 mov r9d,3561
 call wt25_audit
 lea rdi,[rbx+WT25_FRAME]
 mov rsi,r13
 lea rdx,[rbx+WT25_DECISION]
 mov ecx,3561
 lea r8,[rbx+WT25_WORK]
 mov r9d,64
 call trnm_witness_owned_transport_v25_physical_private@PLT
 mov [rbx+120],rax
 mov QWORD PTR [rbx+112],1
 mov rdi,rbx
 mov esi,231
 lea rdx,[rbx+WT25_FRAME]
 mov rcx,r13
 lea r8,[rbx+WT25_DECISION]
 mov r9d,3561
 call wt25_audit
 /* Dispatch only the complete untrusted reply to original authentication. */
 cmp QWORD PTR [rbx+120],198
 jne .Leffect_bad
 cmp QWORD PTR [rbx+WT25_DECISION+24],5
 jne .Leffect_bad
 cmp QWORD PTR [rbx+WT25_DECISION+72],3481
 jne .Leffect_bad
 mov rdi,r14
 lea rsi,[rbx+WT25_DECISION+80]
 mov ecx,3481
 rep movsb
 mov eax,3481
 jmp .Leffect_done
.Leffect_local:
 mov rdi,[rbx+40]
 mov rdx,r12
 mov rcx,r13
 mov r8,r14
 mov r9,r15
 call QWORD PTR [rbx+24]
 jmp .Leffect_done
.Leffect_bad:
 xor eax,eax
.Leffect_done:
 cld
 add rsp,24
 pop r15
 pop r14
 pop r13
 pop r12
 pop rbx
 pop rbp
 ret
.size wt25_effect,.-wt25_effect

.globl trnm_witness_owned_transport_v25_is_unavailable
.type trnm_witness_owned_transport_v25_is_unavailable,@function
trnm_witness_owned_transport_v25_is_unavailable:
 cld
 test rdi,rdi
 jz .Lget_bad
 movabs rax,WT25_MAGIC
 cmp [rdi],rax
 jne .Lget_bad
 cmp QWORD PTR [rdi+8],0
 jne .Lget_bad
 mov rax,[rdi+80]
 ret
.size trnm_witness_owned_transport_v25_is_unavailable,.-trnm_witness_owned_transport_v25_is_unavailable

.globl trnm_witness_owned_transport_v25_requires_cas_reconciliation
.type trnm_witness_owned_transport_v25_requires_cas_reconciliation,@function
trnm_witness_owned_transport_v25_requires_cas_reconciliation:
 cld
 test rdi,rdi
 jz .Lget_bad
 movabs rax,WT25_MAGIC
 cmp [rdi],rax
 jne .Lget_bad
 cmp QWORD PTR [rdi+8],0
 jne .Lget_bad
 mov rax,[rdi+88]
 ret
.Lget_bad:
 mov eax,107
 ret
.size trnm_witness_owned_transport_v25_requires_cas_reconciliation,.-trnm_witness_owned_transport_v25_requires_cas_reconciliation

.globl trnm_witness_owned_transport_v25_last_result
.type trnm_witness_owned_transport_v25_last_result,@function
trnm_witness_owned_transport_v25_last_result:
 push rbx
 cld
 mov rbx,rdi
 test rbx,rbx
 jz .Llast_107
 movabs rax,WT25_MAGIC
 cmp [rbx],rax
 jne .Llast_107
 cmp QWORD PTR [rbx+8],0
 jne .Llast_107
 test rsi,rsi
 jz .Llast_102
 cmp rdx,112
 jb .Llast_102
 mov r10,rbx
 add r10,WT25_BYTES
 jc .Llast_107
 mov r11,rsi
 add r11,112
 jc .Llast_107
 cmp rsi,r10
 jae .Llast_copy
 cmp r11,rbx
 ja .Llast_107
.Llast_copy:
 cmp QWORD PTR [rbx+144],0
 je .Llast_100
 mov rdi,rsi
 lea rsi,[rbx+WT25_DIAGNOSTIC]
 mov ecx,112
 rep movsb
 xor eax,eax
 jmp .Llast_done
.Llast_100:
 mov eax,100
 jmp .Llast_done
.Llast_102:
 mov eax,102
 jmp .Llast_done
.Llast_107:
 mov eax,107
.Llast_done:
 pop rbx
 ret
.size trnm_witness_owned_transport_v25_last_result,.-trnm_witness_owned_transport_v25_last_result

.globl trnm_witness_owned_transport_v25_binding_id
.type trnm_witness_owned_transport_v25_binding_id,@function
trnm_witness_owned_transport_v25_binding_id:
 cld
 test rdi,rdi
 jz .Lview_bad
 movabs rax,WT25_MAGIC
 cmp [rdi],rax
 jne .Lview_bad
 cmp QWORD PTR [rdi+8],0
 jne .Lview_bad
 mov rdi,[rdi+16]
 jmp trnm_witness_constructor_v17_binding_id@PLT
.size trnm_witness_owned_transport_v25_binding_id,.-trnm_witness_owned_transport_v25_binding_id

.globl trnm_witness_owned_transport_v25_canonical
.type trnm_witness_owned_transport_v25_canonical,@function
trnm_witness_owned_transport_v25_canonical:
 cld
 test rdi,rdi
 jz .Lview_bad
 movabs rax,WT25_MAGIC
 cmp [rdi],rax
 jne .Lview_bad
 cmp QWORD PTR [rdi+8],0
 jne .Lview_bad
 mov rdi,[rdi+16]
 jmp trnm_witness_constructor_v17_canonical@PLT
.Lview_bad:
 xor eax,eax
 xor edx,edx
 ret
.size trnm_witness_owned_transport_v25_canonical,.-trnm_witness_owned_transport_v25_canonical

.globl trnm_witness_owned_transport_v25_close
.type trnm_witness_owned_transport_v25_close,@function
trnm_witness_owned_transport_v25_close:
 push rbx
 push r12
 push r13
 cld
 mov rbx,rdi
 test rbx,rbx
 jz .Lclose_bad
 movabs rax,WT25_MAGIC
 cmp [rbx],rax
 jne .Lclose_bad
 mov eax,1
 xchg rax,[rbx+8]
 test rax,rax
 jnz .Lclose_bad
 mov rdi,[rbx+16]
 call trnm_witness_constructor_v17_close@PLT
 mov r12,rax
 test rax,rax
 jz .Lclose_consume
 cmp rax,118
 je .Lclose_consume
 mov QWORD PTR [rbx+8],0
 jmp .Lclose_bad
.Lclose_consume:
 mov rdi,rbx
 mov ecx,WT25_BYTES
 xor eax,eax
 rep stosb
 mov rdi,rbx
 call free@PLT
 mov rax,r12
 jmp .Lclose_done
.Lclose_bad:
 mov eax,107
.Lclose_done:
 cld
 pop r13
 pop r12
 pop rbx
 ret
.size trnm_witness_owned_transport_v25_close,.-trnm_witness_owned_transport_v25_close
.section .note.GNU-stack,"",@progbits
