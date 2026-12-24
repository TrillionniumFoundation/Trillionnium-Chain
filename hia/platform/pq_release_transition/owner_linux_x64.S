/* Independent native reference; delivered relocation object is emitted by HIA.
 * Native release acceptance owns immutable bootstrap keys and mutable history.
 * Private initial-owner layout is bound to its unchanged reviewed source. */
.intel_syntax noprefix
.text
.set T_MAGIC,0x31534e4152545150
.set T_HEADER,64
.set A_INITIAL,32
.set A_TIME,56
.set A_EVENTS,64
.set A_HISTORY_COUNT,72
.set A_CHECKPOINT,80
.set A_ROOT_DIGEST,112
.set A_GENERATION,144
.set A_EXPIRY,152
.set A_NETWORK,160
.set A_VERSIONS,192
.set A_CURRENT,256
.set A_HISTORY,512
.set A_BYTES,164352
.set I_HEADER,256
.set I_ROOT,32
.set I_MAP,40
.set I_MAP_IDS,656
.set I_MAP_ROLES,3216
.set META_BYTES,176
.set MESSAGE_BYTES,184
.set PROFILE_BYTES,29
.set CHECKPOINT_DOMAIN_BYTES,30
.macro ENTER amount
 push rbx
 push rbp
 push r12
 push r13
 push r14
 push r15
 sub rsp,\amount
 mov r12,rsp
.endm
.macro LEAVE amount
 add rsp,\amount
 pop r15
 pop r14
 pop r13
 pop r12
 pop rbp
 pop rbx
 ret
.endm
.macro PUBLIC name
 .globl \name
 .type \name,@function
\name:
.endm

/* Private equality over public metadata, with no constant-time claim. */
t_equal:
 xor eax,eax
 xor ecx,ecx
t_equal_loop:
 cmp rcx,rdx
 jae t_equal_yes
 mov r8b,[rdi+rcx]
 cmp r8b,[rsi+rcx]
 jne t_equal_done
 inc rcx
 jmp t_equal_loop
t_equal_yes:
 mov eax,1
t_equal_done:
 ret

/* kind, total byte extent. Zero initialize every byte before publication. */
t_new:
 push rbx
 push rbp
 sub rsp,8
 mov rbx,rdi
 mov rbp,rsi
 mov rdi,rsi
 call malloc@PLT
 test rax,rax
 jz t_new_done
 mov r8,rax
 mov rdi,rax
 mov rcx,rbp
 xor eax,eax
 cld
 rep stosb
 movabs rax,T_MAGIC
 mov [r8],rax
 mov [r8+8],rbx
 mov [r8+16],rbp
 mov rax,r8
t_new_done:
 add rsp,8
 pop rbp
 pop rbx
 ret

PUBLIC trnm_pq_transition_kind
 test rdi,rdi
 jz t_zero
 movabs rax,T_MAGIC
 cmp [rdi],rax
 jne t_zero
 mov rax,[rdi+8]
 ret
t_zero:
 xor eax,eax
 ret

PUBLIC trnm_pq_transition_drop
 test rdi,rdi
 jz t_zero
 movabs rax,T_MAGIC
 cmp [rdi],rax
 jne t_bad_scalar
 push rbx
 mov rbx,rdi
 cmp qword ptr [rbx+8],1
 jne t_drop_storage
 mov rdi,[rbx+A_INITIAL]
 call trnm_pq_release_drop@PLT
t_drop_storage:
 mov rdi,rbx
 mov rcx,[rbx+16]
 xor eax,eax
 cld
 rep stosb
 mov rdi,rbx
 call free@PLT
 pop rbx
 xor eax,eax
 ret
t_bad_scalar:
 mov eax,104
 ret

/* Convert a genuine original business error code or local ABI refusal. */
t_error:
 cmp rdi,100
 jae t_error_abi
 push rbx
 mov rbx,rdi
 mov edi,255
 mov esi,T_HEADER
 call t_new
 test rax,rax
 jz t_error_alloc
 mov [rax+48],rbx
 mov rdx,rax
 xor eax,eax
 pop rbx
 ret
t_error_alloc:
 pop rbx
 mov eax,103
 xor edx,edx
 ret
t_error_abi:
 mov rax,rdi
 xor edx,edx
 ret

PUBLIC trnm_pq_transition_metadata_from_rlm1
 ENTER 24
 mov [r12],rdi
 test rdi,rdi
 jz t_meta_bad
 cmp rsi,META_BYTES+8
 jne t_meta_bad
 movabs rax,0x314154454d504c52
 cmp [rdi],rax
 jne t_meta_bad
 mov rax,[rdi+8+32]
 dec rax
 cmp rax,3
 ja t_meta_bad
 cmp qword ptr [rdi+8+96],1
 ja t_meta_bad
 cmp qword ptr [rdi+8+168],1
 ja t_meta_bad
 cmp qword ptr [rdi+8+96],0
 jne t_meta_shape_ok
 mov rax,[rdi+8+104]
 or rax,[rdi+8+112]
 or rax,[rdi+8+120]
 or rax,[rdi+8+128]
 jnz t_meta_bad
t_meta_shape_ok:
 mov edi,2
 mov esi,T_HEADER+META_BYTES
 call t_new
 test rax,rax
 jz t_meta_alloc
 mov [r12+8],rax
 lea rdi,[rax+T_HEADER]
 mov rsi,[r12]
 add rsi,8
 mov ecx,META_BYTES/8
 cld
 rep movsq
 mov rdx,[r12+8]
 xor eax,eax
 LEAVE 24
t_meta_bad:
 mov eax,104
 xor edx,edx
 LEAVE 24
t_meta_alloc:
 mov eax,103
 xor edx,edx
 LEAVE 24

/* Borrowed typed metadata body -> complete original 184-byte message. */
t_encode_message:
 mov r10,rdi
 mov r11,rsi
 mov rdi,rsi
 lea rsi,[rip+t_profile]
 mov ecx,PROFILE_BYTES
 cld
 rep movsb
 mov al,[r10+32]
 stosb
 mov rsi,r10
 mov ecx,32
 rep movsb
 mov rax,[r10+40]
 bswap rax
 stosq
 mov rax,[r10+48]
 bswap rax
 stosq
 mov rax,[r10+56]
 bswap rax
 stosq
 lea rsi,[r10+64]
 mov ecx,32
 rep movsb
 mov al,[r10+96]
 stosb
 lea rsi,[r10+104]
 mov ecx,64
 rep movsb
 mov al,[r10+168]
 stosb
 ret

PUBLIC trnm_pq_transition_metadata_signing_message
 ENTER 24
 mov [r12],rdi
 call trnm_pq_transition_kind
 cmp rax,2
 jne t_message_bad
 mov edi,4
 mov esi,T_HEADER+MESSAGE_BYTES
 call t_new
 test rax,rax
 jz t_message_alloc
 mov [r12+8],rax
 mov qword ptr [rax+24],MESSAGE_BYTES
 lea rsi,[rax+T_HEADER]
 mov rdi,[r12]
 add rdi,T_HEADER
 call t_encode_message
 mov rdx,[r12+8]
 xor eax,eax
 LEAVE 24
t_message_bad:
 mov eax,104
 xor edx,edx
 LEAVE 24
t_message_alloc:
 mov eax,103
 xor edx,edx
 LEAVE 24

PUBLIC trnm_pq_transition_bootstrap_pinned
 ENTER 56
 mov [r12],rdx
 mov qword ptr [r12+8],0
 call trnm_pq_release_bootstrap_pinned@PLT
 test rax,rax
 jnz t_boot_return
 mov [r12+8],rdx
 mov rdi,rdx
 call trnm_pq_release_kind@PLT
 cmp rax,3
 je t_boot_owned
 cmp rax,255
 jne t_boot_internal
 mov rdi,[r12+8]
 call trnm_pq_release_error_code@PLT
 mov [r12+16],rax
 jmp t_boot_cleanup
t_boot_owned:
 mov edi,1
 mov esi,A_BYTES
 call t_new
 test rax,rax
 jz t_boot_alloc
 mov rbx,rax
 mov rbp,[r12+8]
 mov [rbx+A_INITIAL],rbp
 mov rax,[r12]
 mov [rbx+A_TIME],rax
 lea rdi,[rbx+A_CHECKPOINT]
 lea rsi,[rbp+96]
 mov ecx,4
 cld
 rep movsq
 lea rdi,[rbx+A_ROOT_DIGEST]
 lea rsi,[rbp+64]
 mov ecx,4
 rep movsq
 mov rbp,[rbp+I_ROOT]
 mov rax,[rbp+I_HEADER+40]
 mov [rbx+A_GENERATION],rax
 mov rax,[rbp+I_HEADER+48]
 mov [rbx+A_EXPIRY],rax
 lea rdi,[rbx+A_NETWORK]
 lea rsi,[rbp+I_HEADER+8]
 mov ecx,4
 rep movsq
 xor eax,eax
 mov rdx,rbx
 LEAVE 56
t_boot_alloc:
 mov qword ptr [r12+16],103
 jmp t_boot_cleanup
t_boot_internal:
 mov qword ptr [r12+16],105
t_boot_cleanup:
 mov rdi,[r12+8]
 call trnm_pq_release_drop@PLT
 mov rdi,[r12+16]
 call t_error
t_boot_return:
 LEAVE 56

/* Native SHA-256 with its unchanged exact output/workspace contract. */
t_hash256:
 ENTER 1096
 mov ecx,32
 mov r8,r12
 mov r9d,1088
 call trnm_pq_release_sha256_private
 cmp rax,32
 sete al
 movzx eax,al
 xor eax,1
 mov [r12+1088],rax
 mov rdi,r12
 mov ecx,1088
 xor eax,eax
 cld
 rep stosb
 mov rax,[r12+1088]
 LEAVE 1096

/* auth + metadata + signature rows + count + trusted now.
 * Frame: 0 auth, 8 metadata body,16 signatures,24 count,32 now,40 role index,
 * 48 current pointer,56 existed in history,64 message[184],248 new checkpoint,
 * 280 prepared verifiers[16],408 temporary verifier result,416 result owner,
 * 424 bootstrap map,432 original canonical role,440 index,448 canonical key,
 * 456 error,464 hash frame[262]. Total 744; no owner writes before commit. */
PUBLIC trnm_pq_transition_accept
 ENTER 744
 mov [r12],rdi
 mov [r12+8],rsi
 mov [r12+16],rdx
 mov [r12+24],rcx
 mov [r12+32],r8
 mov qword ptr [r12+408],0
 mov qword ptr [r12+416],0
 call trnm_pq_transition_kind
 cmp rax,1
 jne t_accept_argument
 mov rdi,[r12+8]
 call trnm_pq_transition_kind
 cmp rax,2
 jne t_accept_argument
 add qword ptr [r12+8],T_HEADER
 mov rbx,[r12]
 mov rbp,[r12+8]
 mov rax,[rbp+32]
 dec rax
 mov [r12+40],rax
 shl rax,6
 lea rax,[rbx+A_CURRENT+rax]
 mov [r12+48],rax
 cmp qword ptr [rbx+A_EVENTS],8192
 jae t_accept_history
 mov rax,[r12+32]
 cmp rax,[rbx+A_TIME]
 jb t_accept_clock
 cmp [rbx+A_EXPIRY],rax
 jbe t_accept_expired
 cmp [rbp+56],rax
 jbe t_accept_expired
 mov rax,[rbp+56]
 cmp rax,[rbx+A_EXPIRY]
 ja t_accept_expired
 lea rdi,[rbp]
 lea rsi,[rbx+A_NETWORK]
 mov edx,32
 call t_equal
 test eax,eax
 jz t_accept_authority
 mov rax,[rbp+40]
 cmp rax,[rbx+A_GENERATION]
 jne t_accept_authority
 lea rdi,[rbp+64]
 lea rsi,[rbx+A_CHECKPOINT]
 mov edx,32
 call t_equal
 test eax,eax
 jz t_accept_checkpoint
 mov r13,[r12+48]
 mov rax,[rbp+96]
 cmp rax,[r13]
 jne t_accept_checkpoint
 test rax,rax
 jz t_accept_version
 lea rdi,[rbp+104]
 lea rsi,[r13+24]
 mov edx,32
 call t_equal
 test eax,eax
 jz t_accept_checkpoint
t_accept_version:
 mov rcx,[r12+40]
 mov rax,[rbx+A_VERSIONS+rcx*8]
 add rax,1
 jc t_accept_version_bad
 cmp rax,[rbp+48]
 jne t_accept_version_bad
 mov rax,[rbp+136]
 or rax,[rbp+144]
 or rax,[rbp+152]
 or rax,[rbp+160]
 jz t_accept_content
 mov qword ptr [r12+56],0
 xor r14d,r14d
t_accept_find_history:
 cmp r14,[rbx+A_HISTORY_COUNT]
 jae t_accept_history_found
 imul rax,r14,40
 lea r15,[rbx+A_HISTORY+rax]
 mov rax,[rbp+32]
 cmp rax,[r15]
 jne t_accept_history_next
 lea rdi,[r15+8]
 lea rsi,[rbp+136]
 mov edx,32
 call t_equal
 test eax,eax
 jz t_accept_history_next
 mov qword ptr [r12+56],1
 jmp t_accept_history_found
t_accept_history_next:
 inc r14
 jmp t_accept_find_history
t_accept_history_found:
 mov rax,[r12+56]
 test rax,rax
 jz t_accept_rollback_compare
 cmp qword ptr [r13],0
 je t_accept_rollback_compare
 lea rdi,[r13+24]
 lea rsi,[rbp+136]
 mov edx,32
 call t_equal
 xor eax,1
t_accept_rollback_compare:
 cmp rax,[rbp+168]
 jne t_accept_rollback
 cmp qword ptr [rbp+32],4
 jne t_accept_capacity
 lea r15,[rbx+A_CURRENT+128]
 cmp qword ptr [r15],0
 je t_accept_unpublished
 lea rdi,[r15+24]
 lea rsi,[rbp+136]
 mov edx,32
 call t_equal
 test eax,eax
 jz t_accept_unpublished
 mov rax,[r15+8]
 cmp rax,[rbx+A_GENERATION]
 jne t_accept_unpublished
 mov rax,[r12+32]
 cmp [r15+16],rax
 jbe t_accept_unpublished
t_accept_capacity:
 cmp qword ptr [r12+56],0
 jne t_accept_message
 cmp qword ptr [rbx+A_HISTORY_COUNT],4096
 jae t_accept_history
t_accept_message:
 mov rdi,rbp
 lea rsi,[r12+64]
 call t_encode_message
 mov rax,[rbx+A_INITIAL]
 mov rdx,[rax+I_MAP]
 mov [r12+424],rdx
 mov rax,[rax+I_ROOT]
 mov rcx,[rbp+32]
 mov rdx,[rax+64+rcx*8]
 test rdx,rdx
 jz t_accept_missing
 lea rdx,[rax+I_HEADER+rdx]
 mov [r12+432],rdx
 movzx eax,word ptr [rdx]
 cmp [r12+24],rax
 jb t_accept_insufficient
 cmp qword ptr [r12+24],16
 ja t_accept_insufficient
 cmp qword ptr [r12+16],0
 je t_accept_argument
 mov qword ptr [r12+440],0
t_accept_preflight:
 mov r14,[r12+440]
 cmp r14,[r12+24]
 jae t_accept_verify_start
 imul rax,r14,48
 mov r15,[r12+16]
 add r15,rax
 xor r13d,r13d
t_accept_duplicate_loop:
 cmp r13,r14
 jae t_accept_lookup
 imul rax,r13,48
 mov rsi,[r12+16]
 add rsi,rax
 mov rdi,r15
 mov edx,32
 call t_equal
 test eax,eax
 jnz t_accept_duplicate
 inc r13
 jmp t_accept_duplicate_loop
t_accept_lookup:
 mov rbx,[r12+424]
 mov rcx,[rbp+32]
 shl rcx,4
 mov r13,[rbx+I_MAP_ROLES+rcx]
 mov r14,[rbx+I_MAP_ROLES+rcx+8]
 add r14,r13
 mov rax,[r12+432]
 add rax,10
 mov [r12+448],rax
t_accept_lookup_loop:
 cmp r13,r14
 jae t_accept_unknown
 mov rax,r13
 shl rax,5
 lea rdi,[rbx+I_MAP_IDS+rax]
 mov rsi,r15
 mov edx,32
 call t_equal
 test eax,eax
 jnz t_accept_key_found
 mov rax,[r12+448]
 mov rdx,[rax+32]
 lea rax,[rax+rdx+40]
 mov [r12+448],rax
 inc r13
 jmp t_accept_lookup_loop
t_accept_key_found:
 mov r14,[rbx+16+r13*8]
 mov rdi,r14
 call trnm_pq_key_public_key_id@PLT
 cmp rdx,32
 jne t_accept_key_bad
 mov rdi,rax
 mov rsi,r15
 call t_equal
 test eax,eax
 jz t_accept_key_bad
 mov rdi,r14
 call trnm_pq_key_public_spki@PLT
 mov rsi,[r12+448]
 cmp rdx,[rsi+32]
 jne t_accept_key_bad
 add rsi,40
 mov rdi,rax
 call t_equal
 test eax,eax
 jz t_accept_key_bad
 cmp qword ptr [r15+40],3309
 jne t_accept_signature
 cmp qword ptr [r15+32],0
 je t_accept_argument
 mov rcx,[r12+440]
 mov [r12+280+rcx*8],r14
 inc qword ptr [r12+440]
 jmp t_accept_preflight
t_accept_verify_start:
 mov qword ptr [r12+440],0
t_accept_verify:
 mov rcx,[r12+440]
 cmp rcx,[r12+24]
 jae t_accept_propose
 mov rdi,[r12+280+rcx*8]
 imul rax,rcx,48
 add rax,[r12+16]
 mov rcx,[rax+32]
 mov r8d,3309
 lea rsi,[r12+64]
 mov edx,MESSAGE_BYTES
 call trnm_pq_verify_exact_message@PLT
 mov [r12+408],rdx
 test rax,rax
 jnz t_accept_abi_from_rax
 mov rdi,rdx
 call trnm_pq_kind@PLT
 cmp rax,102
 jne t_accept_signature
 mov rdi,[r12+408]
 call trnm_pq_drop@PLT
 mov qword ptr [r12+408],0
 inc qword ptr [r12+440]
 jmp t_accept_verify
t_accept_propose:
 lea rdi,[r12+464]
 lea rsi,[rip+t_checkpoint_domain]
 mov ecx,CHECKPOINT_DOMAIN_BYTES
 cld
 rep movsb
 mov rbx,[r12]
 lea rsi,[rbx+A_CHECKPOINT]
 mov ecx,4
 rep movsq
 mov rax,[r12+32]
 bswap rax
 stosq
 mov rax,MESSAGE_BYTES
 bswap rax
 stosq
 lea rsi,[r12+64]
 mov ecx,MESSAGE_BYTES
 rep movsb
 lea rdi,[r12+464]
 mov esi,CHECKPOINT_DOMAIN_BYTES+32+8+8+MESSAGE_BYTES
 lea rdx,[r12+248]
 call t_hash256
 test eax,eax
 jnz t_accept_internal
 mov edi,3
 mov esi,T_HEADER+80
 call t_new
 test rax,rax
 jz t_accept_allocation
 mov [r12+416],rax
 mov rbp,[r12+8]
 mov rdx,[rbp+32]
 mov [rax+64],rdx
 mov rdx,[rbp+48]
 mov [rax+72],rdx
 lea rdi,[rax+80]
 lea rsi,[rbp+136]
 mov ecx,4
 rep movsq
 lea rsi,[r12+248]
 mov ecx,4
 rep movsq
 /* No fallible action remains. Publish the complete accepted transition. */
 mov rbx,[r12]
 mov rcx,[r12+40]
 mov rax,[rbp+48]
 mov [rbx+A_VERSIONS+rcx*8],rax
 mov r13,[r12+48]
 mov qword ptr [r13],1
 mov rax,[rbp+40]
 mov [r13+8],rax
 mov rax,[rbp+56]
 mov [r13+16],rax
 lea rdi,[r13+24]
 lea rsi,[rbp+136]
 mov ecx,4
 rep movsq
 cmp qword ptr [r12+56],0
 jne t_accept_commit_frontier
 imul rax,qword ptr [rbx+A_HISTORY_COUNT],40
 lea rdi,[rbx+A_HISTORY+rax]
 mov rax,[rbp+32]
 stosq
 lea rsi,[rbp+136]
 mov ecx,4
 rep movsq
 inc qword ptr [rbx+A_HISTORY_COUNT]
t_accept_commit_frontier:
 lea rdi,[rbx+A_CHECKPOINT]
 lea rsi,[r12+248]
 mov ecx,4
 rep movsq
 mov rax,[r12+32]
 mov [rbx+A_TIME],rax
 inc qword ptr [rbx+A_EVENTS]
 xor eax,eax
 mov rdx,[r12+416]
 LEAVE 744
t_accept_history:
 mov eax,18
 jmp t_accept_refuse
t_accept_clock:
 mov eax,9
 jmp t_accept_refuse
t_accept_expired:
 mov eax,10
 jmp t_accept_refuse
t_accept_authority:
 mov eax,11
 jmp t_accept_refuse
t_accept_checkpoint:
 mov eax,12
 jmp t_accept_refuse
t_accept_version_bad:
 mov eax,14
 jmp t_accept_refuse
t_accept_content:
 mov eax,15
 jmp t_accept_refuse
t_accept_rollback:
 mov eax,16
 jmp t_accept_refuse
t_accept_unpublished:
 mov eax,17
 jmp t_accept_refuse
t_accept_missing:
 mov eax,4
 jmp t_accept_refuse
t_accept_insufficient:
 mov eax,19
 jmp t_accept_refuse
t_accept_duplicate:
 mov eax,20
 jmp t_accept_refuse
t_accept_unknown:
 mov eax,21
 jmp t_accept_refuse
t_accept_signature:
 mov eax,22
 jmp t_accept_refuse
t_accept_key_bad:
 mov eax,2
 jmp t_accept_refuse
t_accept_argument:
 mov eax,104
 jmp t_accept_refuse
t_accept_internal:
 mov eax,105
 jmp t_accept_refuse
t_accept_allocation:
 mov eax,103
t_accept_abi_from_rax:
t_accept_refuse:
 mov [r12+456],rax
 mov rdi,[r12+408]
 test rdi,rdi
 jz t_accept_refuse_result
 call trnm_pq_drop@PLT
t_accept_refuse_result:
 mov rdi,[r12+416]
 call trnm_pq_transition_drop
 mov rdi,[r12+456]
 call t_error
 LEAVE 744

PUBLIC trnm_pq_transition_check_current
 ENTER 56
 mov [r12],rdi
 mov [r12+8],rsi
 mov [r12+16],rdx
 mov [r12+24],rcx
 mov [r12+32],r8
 call trnm_pq_transition_kind
 cmp rax,1
 jne t_current_argument
 mov rax,[r12+8]
 dec rax
 cmp rax,3
 ja t_current_argument
 cmp qword ptr [r12+16],0
 je t_current_argument
 cmp qword ptr [r12+24],0
 je t_current_argument
 mov rbx,[r12]
 lea rdi,[rbx+A_CHECKPOINT]
 mov rsi,[r12+24]
 mov edx,32
 call t_equal
 test eax,eax
 jz t_current_checkpoint
 mov rbp,[r12+32]
 cmp rbp,[rbx+A_TIME]
 jb t_current_clock
 cmp [rbx+A_EXPIRY],rbp
 jbe t_current_expired
 mov rax,[r12+8]
 dec rax
 shl rax,6
 lea r13,[rbx+A_CURRENT+rax]
 cmp qword ptr [r13],0
 je t_current_absent
 lea rdi,[r13+24]
 mov rsi,[r12+16]
 mov edx,32
 call t_equal
 test eax,eax
 jz t_current_absent
 mov rax,[r13+8]
 cmp rax,[rbx+A_GENERATION]
 jne t_current_authority
 cmp [r13+16],rbp
 jbe t_current_expired
 cmp qword ptr [r12+8],4
 jne t_current_success
 lea r13,[rbx+A_CURRENT+128]
 cmp qword ptr [r13],0
 je t_current_unpublished
 lea rdi,[r13+24]
 mov rsi,[r12+16]
 mov edx,32
 call t_equal
 test eax,eax
 jz t_current_unpublished
 mov rax,[r13+8]
 cmp rax,[rbx+A_GENERATION]
 jne t_current_unpublished
 cmp [r13+16],rbp
 jbe t_current_unpublished
t_current_success:
 mov edi,5
 mov esi,T_HEADER
 call t_new
 test rax,rax
 jz t_current_allocation
 mov rdx,rax
 xor eax,eax
 LEAVE 56
t_current_checkpoint:
 mov edi,12
 jmp t_current_error
t_current_clock:
 mov edi,9
 jmp t_current_error
t_current_expired:
 mov edi,10
 jmp t_current_error
t_current_absent:
 mov edi,13
 jmp t_current_error
t_current_authority:
 mov edi,11
 jmp t_current_error
t_current_unpublished:
 mov edi,17
 jmp t_current_error
t_current_argument:
 mov edi,104
 jmp t_current_error
t_current_allocation:
 mov edi,103
t_current_error:
 call t_error
 LEAVE 56

.macro CHECK_KIND expected,failure
 test rdi,rdi
 jz \failure
 movabs rax,T_MAGIC
 cmp [rdi],rax
 jne \failure
 cmp qword ptr [rdi+8],\expected
 jne \failure
.endm
.macro AUTH_VIEW name,offset
PUBLIC \name
 CHECK_KIND 1,t_view_zero
 lea rax,[rdi+\offset]
 mov edx,32
 ret
.endm
AUTH_VIEW trnm_pq_transition_authority_checkpoint,A_CHECKPOINT
AUTH_VIEW trnm_pq_transition_authority_root_digest,A_ROOT_DIGEST
PUBLIC trnm_pq_transition_authority_root_generation
 CHECK_KIND 1,t_zero
 mov rax,[rdi+A_GENERATION]
 ret
PUBLIC trnm_pq_transition_authority_role_version
 CHECK_KIND 1,t_zero
 dec rsi
 cmp rsi,3
 ja t_zero
 mov rax,[rdi+A_VERSIONS+rsi*8]
 ret
PUBLIC trnm_pq_transition_authority_current_content
 CHECK_KIND 1,t_view_zero
 dec rsi
 cmp rsi,3
 ja t_view_zero
 shl rsi,6
 lea rax,[rdi+A_CURRENT+rsi]
 cmp qword ptr [rax],0
 je t_view_zero
 add rax,24
 mov edx,32
 ret
PUBLIC trnm_pq_transition_verified_role
 CHECK_KIND 3,t_zero
 mov rax,[rdi+64]
 ret
PUBLIC trnm_pq_transition_verified_version
 CHECK_KIND 3,t_zero
 mov rax,[rdi+72]
 ret
.macro VERIFIED_VIEW name,offset
PUBLIC \name
 CHECK_KIND 3,t_view_zero
 lea rax,[rdi+\offset]
 mov edx,32
 ret
.endm
VERIFIED_VIEW trnm_pq_transition_verified_content,80
VERIFIED_VIEW trnm_pq_transition_verified_checkpoint,112
PUBLIC trnm_pq_transition_bytes
 test rdi,rdi
 jz t_view_zero
 movabs rax,T_MAGIC
 cmp [rdi],rax
 jne t_view_zero
 mov rax,[rdi+8]
 cmp rax,4
 je t_bytes_ok
 cmp rax,6
 jne t_view_zero
t_bytes_ok:
 lea rax,[rdi+T_HEADER]
 mov rdx,[rdi+24]
 ret
t_view_zero:
 xor eax,eax
 xor edx,edx
 ret
PUBLIC trnm_pq_transition_error_code
 CHECK_KIND 255,t_zero
 mov rax,[rdi+48]
 ret
PUBLIC trnm_pq_transition_error_display
 ENTER 40
 call trnm_pq_transition_error_code
 test rax,rax
 jz t_display_bad
 cmp rax,24
 ja t_display_bad
 dec rax
 lea rbx,[rip+t_error_offsets]
 movsxd rcx,dword ptr [rbx+rax*4]
 add rbx,rcx
 xor ebp,ebp
t_display_length:
 cmp byte ptr [rbx+rbp],0
 je t_display_allocate
 inc rbp
 jmp t_display_length
t_display_allocate:
 mov edi,6
 lea rsi,[rbp+T_HEADER+21]
 call t_new
 test rax,rax
 jz t_display_alloc
 mov [r12],rax
 lea rcx,[rbp+21]
 mov [rax+24],rcx
 lea rdi,[rax+T_HEADER]
 lea rsi,[rip+t_error_prefix]
 mov ecx,21
 cld
 rep movsb
 mov rsi,rbx
 mov rcx,rbp
 rep movsb
 mov rdx,[r12]
 xor eax,eax
 LEAVE 40
t_display_bad:
 mov eax,104
 xor edx,edx
 LEAVE 40
t_display_alloc:
 mov eax,103
 xor edx,edx
 LEAVE 40

.section .rodata
t_profile:
 .ascii "TRNM/Release/PQ/ML-DSA-65/v1\0"
t_profile_end:
.if t_profile_end-t_profile != PROFILE_BYTES
.error "profile width"
.endif
t_checkpoint_domain:
 .ascii "TRNM/Release/PQ/Checkpoint/v1\0"
t_checkpoint_domain_end:
.if t_checkpoint_domain_end-t_checkpoint_domain != CHECKPOINT_DOMAIN_BYTES
.error "checkpoint domain width"
.endif
t_error_prefix:
 .ascii "PQ release rejected: "
t_error_offsets:
 .long t_err1-t_error_offsets,t_err2-t_error_offsets,t_err3-t_error_offsets,t_err4-t_error_offsets
 .long t_err5-t_error_offsets,t_err6-t_error_offsets,t_err7-t_error_offsets,t_err8-t_error_offsets
 .long t_err9-t_error_offsets,t_err10-t_error_offsets,t_err11-t_error_offsets,t_err12-t_error_offsets
 .long t_err13-t_error_offsets,t_err14-t_error_offsets,t_err15-t_error_offsets,t_err16-t_error_offsets
 .long t_err17-t_error_offsets,t_err18-t_error_offsets,t_err19-t_error_offsets,t_err20-t_error_offsets
 .long t_err21-t_error_offsets,t_err22-t_error_offsets,t_err23-t_error_offsets,t_err24-t_error_offsets
t_err1:.asciz "InvalidThreshold"
t_err2:.asciz "InvalidKey"
t_err3:.asciz "InvalidRoot"
t_err4:.asciz "MissingRole"
t_err5:.asciz "CrossRoleKey"
t_err6:.asciz "RootPin"
t_err7:.asciz "RootSequence"
t_err8:.asciz "RetiredKey"
t_err9:.asciz "ClockRollback"
t_err10:.asciz "Expired"
t_err11:.asciz "WrongAuthority"
t_err12:.asciz "CheckpointConflict"
t_err13:.asciz "NotCurrent"
t_err14:.asciz "VersionRollback"
t_err15:.asciz "InvalidContent"
t_err16:.asciz "RollbackApproval"
t_err17:.asciz "UnpublishedActivation"
t_err18:.asciz "HistoryFull"
t_err19:.asciz "InsufficientSignatures"
t_err20:.asciz "DuplicateSigner"
t_err21:.asciz "UnknownSigner"
t_err22:.asciz "SignatureRejected"
t_err23:.asciz "BundleBinding"
t_err24:.asciz "InvalidBundle"
.section .note.GNU-stack,"",@progbits
