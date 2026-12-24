/* New owner: a genuine transition authority plus all retired key IDs. */
.text
.set R_MAGIC,0x31544f5252515150
.set R_HEADER,64
.set R_INNER,32
.set R_RETIRED_COUNT,40
.set R_RETIRED,64
.set R_BYTES,131136
.set A_INITIAL,32
.set A_TIME,56
.set A_EVENTS,64
.set A_CHECKPOINT,80
.set A_ROOT_DIGEST,112
.set A_GENERATION,144
.set A_EXPIRY,152
.set A_NETWORK,160

.macro R_CHECK expected,failure
 test rdi,rdi
 jz \failure
 movabs rax,R_MAGIC
 cmp [rdi],rax
 jne \failure
 cmp qword ptr [rdi+8],\expected
 jne \failure
.endm

r_new:
 push rbx
 push rbp
 sub rsp,8
 mov rbx,rdi
 mov rbp,rsi
 mov rdi,rsi
 call malloc@PLT
 test rax,rax
 jz r_new_done
 mov r8,rax
 mov rdi,rax
 mov rcx,rbp
 xor eax,eax
 cld
 rep stosb
 movabs rax,R_MAGIC
 mov [r8],rax
 mov [r8+8],rbx
 mov [r8+16],rbp
 mov rax,r8
r_new_done:
 add rsp,8
 pop rbp
 pop rbx
 ret

PUBLIC trnm_pq_rotation_kind
 test rdi,rdi
 jz r_zero
 movabs rax,R_MAGIC
 cmp [rdi],rax
 jne r_zero
 mov rax,[rdi+8]
 ret
r_zero:
 xor eax,eax
 ret
r_empty_view:
 xor eax,eax
 xor edx,edx
 ret
r_bad_argument:
 mov eax,104
 xor edx,edx
 ret

PUBLIC trnm_pq_rotation_drop
 test rdi,rdi
 jz r_zero
 movabs rax,R_MAGIC
 cmp [rdi],rax
 jne r_bad_argument
 push rbx
 mov rbx,rdi
 cmp qword ptr [rbx+8],1
 jne r_drop_storage
 mov rdi,[rbx+R_INNER]
 call trnm_pq_transition_drop@PLT
r_drop_storage:
 mov rdi,rbx
 mov rsi,[rbx+16]
 call wipe_free
 pop rbx
 ret

r_error:
 cmp rdi,100
 jae r_error_abi
 push rbx
 mov rbx,rdi
 mov edi,255
 mov esi,R_HEADER
 call r_new
 test rax,rax
 jz r_error_allocation
 mov [rax+48],rbx
 mov rdx,rax
 xor eax,eax
 pop rbx
 ret
r_error_allocation:
 mov eax,103
 xor edx,edx
 pop rbx
 ret
r_error_abi:
 mov rax,rdi
 xor edx,edx
 ret

/* Consume a genuine transition ERROR, preserving its original business code. */
r_transition_error:
 push rbx
 mov rbx,rdi
 call trnm_pq_transition_error_code@PLT
 push rax
 sub rsp,8
 mov rdi,rbx
 call trnm_pq_transition_drop@PLT
 add rsp,8
 pop rdi
 pop rbx
 jmp r_error

PUBLIC trnm_pq_rotation_bootstrap_pinned
 ENTER 24
 call trnm_pq_transition_bootstrap_pinned@PLT
 test rax,rax
 jnz r_bootstrap_return
 mov [r12],rdx
 mov rdi,rdx
 call trnm_pq_transition_kind@PLT
 cmp rax,1
 jne r_bootstrap_business
 mov edi,1
 mov esi,R_BYTES
 call r_new
 test rax,rax
 jz r_bootstrap_allocation
 mov rcx,[r12]
 mov [rax+R_INNER],rcx
 mov rdx,rax
 xor eax,eax
 LEAVE 24
r_bootstrap_business:
 mov rdi,[r12]
 call r_transition_error
 LEAVE 24
r_bootstrap_allocation:
 mov rdi,[r12]
 call trnm_pq_transition_drop@PLT
 mov eax,103
 xor edx,edx
r_bootstrap_return:
 LEAVE 24

PUBLIC trnm_pq_rotation_accept
 R_CHECK 1,r_bad_argument
 mov rdi,[rdi+R_INNER]
 jmp trnm_pq_transition_accept@PLT
PUBLIC trnm_pq_rotation_check_current
 R_CHECK 1,r_bad_argument
 mov rdi,[rdi+R_INNER]
 jmp trnm_pq_transition_check_current@PLT

.macro R_FORWARD name,target,failure
PUBLIC \name
 R_CHECK 1,\failure
 mov rdi,[rdi+R_INNER]
 jmp \target@PLT
.endm
R_FORWARD trnm_pq_rotation_authority_checkpoint,trnm_pq_transition_authority_checkpoint,r_empty_view
R_FORWARD trnm_pq_rotation_authority_root_digest,trnm_pq_transition_authority_root_digest,r_empty_view
R_FORWARD trnm_pq_rotation_authority_root_generation,trnm_pq_transition_authority_root_generation,r_zero
R_FORWARD trnm_pq_rotation_authority_role_version,trnm_pq_transition_authority_role_version,r_zero
R_FORWARD trnm_pq_rotation_authority_current_content,trnm_pq_transition_authority_current_content,r_empty_view

/* Complete cheap offline signer checks. Inputs: root, genuine prepared map,
 * signature span/count, output[16] verifier borrows. No signature math occurs. */
r_preflight:
 ENTER 104
 mov [r12],rdi
 mov [r12+8],rsi
 mov [r12+16],rdx
 mov [r12+24],rcx
 mov [r12+32],r8
 mov rax,[rdi+64]
 lea rax,[rdi+HEADER+rax]
 mov [r12+40],rax
 movzx eax,word ptr [rax]
 cmp rcx,rax
 jb r_preflight_insufficient
 cmp rcx,16
 ja r_preflight_insufficient
 test rdx,rdx
 jz r_preflight_argument
 mov qword ptr [r12+48],0
r_preflight_next:
 mov r14,[r12+48]
 cmp r14,[r12+24]
 jae r_preflight_success
 imul rax,r14,48
 mov r15,[r12+16]
 add r15,rax
 xor r13d,r13d
r_preflight_duplicate_loop:
 cmp r13,r14
 jae r_preflight_lookup
 imul rax,r13,48
 mov rsi,[r12+16]
 add rsi,rax
 mov rdi,r15
 mov edx,32
 call compare_bytes
 test rax,rax
 jz r_preflight_duplicate
 inc r13
 jmp r_preflight_duplicate_loop
r_preflight_lookup:
 mov rbx,[r12+8]
 mov r13,[rbx+MAP_ROLES]
 mov r14,[rbx+MAP_ROLES+8]
 add r14,r13
 mov rax,[r12+40]
 add rax,10
 mov [r12+56],rax
r_preflight_lookup_loop:
 cmp r13,r14
 jae r_preflight_unknown
 mov rax,r13
 shl rax,5
 lea rdi,[rbx+MAP_IDS+rax]
 mov rsi,r15
 mov edx,32
 call compare_bytes
 test rax,rax
 jz r_preflight_found
 mov rax,[r12+56]
 mov rcx,[rax+32]
 lea rax,[rax+rcx+40]
 mov [r12+56],rax
 inc r13
 jmp r_preflight_lookup_loop
r_preflight_found:
 mov r14,[rbx+16+r13*8]
 mov rdi,r14
 call trnm_pq_key_public_key_id@PLT
 cmp rdx,32
 jne r_preflight_key
 mov rdi,rax
 mov rsi,r15
 call compare_bytes
 test rax,rax
 jnz r_preflight_key
 mov rdi,r14
 call trnm_pq_key_public_spki@PLT
 mov rsi,[r12+56]
 cmp rdx,[rsi+32]
 jne r_preflight_key
 add rsi,40
 mov rdi,rax
 call compare_bytes
 test rax,rax
 jnz r_preflight_key
 cmp qword ptr [r15+40],3309
 jne r_preflight_signature
 cmp qword ptr [r15+32],0
 je r_preflight_argument
 mov rax,[r12+32]
 mov rcx,[r12+48]
 mov [rax+rcx*8],r14
 inc qword ptr [r12+48]
 jmp r_preflight_next
r_preflight_success:
 xor eax,eax
 LEAVE 104
r_preflight_insufficient:
 mov eax,19
 LEAVE 104
r_preflight_duplicate:
 mov eax,20
 LEAVE 104
r_preflight_unknown:
 mov eax,21
 LEAVE 104
r_preflight_key:
 mov eax,2
 LEAVE 104
r_preflight_signature:
 mov eax,22
 LEAVE 104
r_preflight_argument:
 mov eax,104
 LEAVE 104

/* Every supplied signature is mathematically verified in supplied order. */
r_verify:
 ENTER 72
 mov [r12],rdi
 mov [r12+8],rsi
 mov [r12+16],rdx
 mov [r12+24],rcx
 mov qword ptr [r12+32],0
 mov qword ptr [r12+40],0
r_verify_next:
 mov rbx,[r12+32]
 cmp rbx,[r12+16]
 jae r_verify_success
 mov rax,[r12+24]
 mov rdi,[rax+rbx*8]
 mov rsi,[r12]
 mov edx,ROOT_MESSAGE_BYTES
 imul rax,rbx,48
 add rax,[r12+8]
 mov rcx,[rax+32]
 mov r8d,3309
 call trnm_pq_verify_exact_message@PLT
 mov [r12+40],rdx
 test rax,rax
 jnz r_verify_cleanup
 mov rdi,rdx
 call trnm_pq_kind@PLT
 cmp rax,102
 jne r_verify_rejected
 mov rdi,[r12+40]
 call trnm_pq_drop@PLT
 mov qword ptr [r12+40],0
 inc qword ptr [r12+32]
 jmp r_verify_next
r_verify_rejected:
 mov eax,22
r_verify_cleanup:
 mov [r12+48],rax
 mov rdi,[r12+40]
 call trnm_pq_drop@PLT
 mov rax,[r12+48]
 LEAVE 72
r_verify_success:
 xor eax,eax
 LEAVE 72

/* Atomic root transition. Scratch owns all proposed objects until both quorums,
 * complete checkpoint, root clone and independent return object are ready. */
PUBLIC trnm_pq_rotation_rotate_root
 mov r10,[rsp+8]
 ENTER 3224
 mov [r12],rdi
 mov [r12+16],rsi
 mov [r12+24],rdx
 mov [r12+32],rcx
 mov [r12+40],r8
 mov [r12+48],r9
 mov [r12+56],r10
 lea rdi,[r12+64]
 xor eax,eax
 mov ecx,395
 cld
 rep stosq
 mov rdi,[r12]
 R_CHECK 1,r_rotate_argument
 mov rbx,[rdi+R_INNER]
 mov [r12+8],rbx
 cmp qword ptr [rbx+A_EVENTS],8192
 jae r_rotate_history
 mov rax,[r12+56]
 cmp rax,[rbx+A_TIME]
 jb r_rotate_clock
 mov rdi,[r12+16]
 call trnm_pq_release_kind@PLT
 cmp rax,1
 jne r_rotate_argument
 mov rdi,[r12+16]
 mov rsi,[r12+56]
 call validate_root
 test rax,rax
 jnz r_rotate_failure
 mov [r12+64],rdx
 mov rbx,[r12+8]
 mov rbp,[r12+16]
 lea rdi,[rbp+HEADER+8]
 lea rsi,[rbx+A_NETWORK]
 mov edx,32
 call compare_bytes
 test rax,rax
 jnz r_rotate_sequence
 lea rdi,[rbp+HEADER+56]
 lea rsi,[rbx+A_ROOT_DIGEST]
 mov edx,32
 call compare_bytes
 test rax,rax
 jnz r_rotate_sequence
 mov rax,[rbx+A_GENERATION]
 add rax,1
 jc r_rotate_sequence
 cmp rax,[rbp+HEADER+40]
 jne r_rotate_sequence
 mov rax,[rbx+A_INITIAL]
 mov rcx,[rax+32]
 mov [r12+104],rcx
 mov rcx,[rax+40]
 mov [r12+112],rcx
 /* Reject any previously retired ID, across every role in the new root. */
 mov qword ptr [r12+136],0
r_rotate_retired_next:
 mov rbx,[r12+64]
 mov rax,[r12+136]
 cmp rax,[rbx+8]
 jae r_rotate_removed_begin
 shl rax,5
 lea r14,[rbx+MAP_IDS+rax]
 mov r13,[r12]
 xor r15d,r15d
r_rotate_retired_loop:
 cmp r15,[r13+R_RETIRED_COUNT]
 jae r_rotate_retired_advance
 mov rax,r15
 shl rax,5
 lea rdi,[r13+R_RETIRED+rax]
 mov rsi,r14
 mov edx,32
 call compare_bytes
 test rax,rax
 jz r_rotate_retired
 inc r15
 jmp r_rotate_retired_loop
r_rotate_retired_advance:
 inc qword ptr [r12+136]
 jmp r_rotate_retired_next
r_rotate_removed_begin:
 mov qword ptr [r12+128],0
r_rotate_old_next:
 mov rbx,[r12+112]
 mov rax,[r12+128]
 cmp rax,[rbx+8]
 jae r_rotate_removed_complete
 shl rax,5
 lea r14,[rbx+MAP_IDS+rax]
 mov r13,[r12+64]
 xor r15d,r15d
r_rotate_new_lookup:
 cmp r15,[r13+8]
 jae r_rotate_removed_append
 mov rax,r15
 shl rax,5
 lea rdi,[r13+MAP_IDS+rax]
 mov rsi,r14
 mov edx,32
 call compare_bytes
 test rax,rax
 jz r_rotate_old_advance
 inc r15
 jmp r_rotate_new_lookup
r_rotate_removed_append:
 mov rax,[r12+120]
 shl rax,5
 lea rdi,[r12+656+rax]
 mov rsi,r14
 mov ecx,4
 cld
 rep movsq
 inc qword ptr [r12+120]
r_rotate_old_advance:
 inc qword ptr [r12+128]
 jmp r_rotate_old_next
r_rotate_removed_complete:
 mov rbx,[r12]
 mov rax,[rbx+R_RETIRED_COUNT]
 add rax,[r12+120]
 cmp rax,4096
 ja r_rotate_history
 mov rdi,[r12+16]
 call encode_root_message
 test rax,rax
 jnz r_rotate_failure
 mov [r12+72],rdx
 mov rdi,[r12+104]
 mov rsi,[r12+112]
 mov rdx,[r12+24]
 mov rcx,[r12+32]
 lea r8,[r12+400]
 call r_preflight
 test rax,rax
 jnz r_rotate_failure
 mov rdi,[r12+16]
 mov rsi,[r12+64]
 mov rdx,[r12+40]
 mov rcx,[r12+48]
 lea r8,[r12+528]
 call r_preflight
 test rax,rax
 jnz r_rotate_failure
 mov rdi,[r12+72]
 add rdi,HEADER
 mov rsi,[r12+24]
 mov rdx,[r12+32]
 lea rcx,[r12+400]
 call r_verify
 test rax,rax
 jnz r_rotate_failure
 mov rdi,[r12+72]
 add rdi,HEADER
 mov rsi,[r12+40]
 mov rdx,[r12+48]
 lea rcx,[r12+528]
 call r_verify
 test rax,rax
 jnz r_rotate_failure
 mov rdi,[r12+72]
 add rdi,HEADER
 mov esi,ROOT_MESSAGE_BYTES
 lea rdx,[r12+160]
 call hash256
 test rax,rax
 jnz r_rotate_internal
 lea rdi,[r12+224]
 lea rsi,[rip+checkpoint_domain]
 mov ecx,CHECKPOINT_DOMAIN_BYTES
 cld
 rep movsb
 mov rsi,[r12+8]
 add rsi,A_CHECKPOINT
 mov ecx,4
 rep movsq
 mov rax,[r12+56]
 bswap rax
 stosq
 mov rax,ROOT_MESSAGE_BYTES
 bswap rax
 stosq
 mov rsi,[r12+72]
 add rsi,HEADER
 mov ecx,ROOT_MESSAGE_BYTES
 rep movsb
 lea rdi,[r12+224]
 mov esi,CHECKPOINT_DOMAIN_BYTES+32+8+8+ROOT_MESSAGE_BYTES
 lea rdx,[r12+192]
 call hash256
 test rax,rax
 jnz r_rotate_internal
 mov rdi,[r12+16]
 call clone_root
 test rax,rax
 jz r_rotate_allocation
 mov [r12+80],rax
 mov edi,2
 mov esi,R_HEADER+32
 call r_new
 test rax,rax
 jz r_rotate_allocation
 mov [r12+88],rax
 mov qword ptr [rax+24],32
 lea rdi,[rax+R_HEADER]
 lea rsi,[r12+192]
 mov ecx,4
 rep movsq
 /* No operation from this point can refuse. Inputs and all proposed objects
  * are owned or stable borrows; publication is exclusive and non-reentrant. */
 mov rbx,[r12]
 mov rax,[rbx+R_RETIRED_COUNT]
 shl rax,5
 lea rdi,[rbx+R_RETIRED+rax]
 lea rsi,[r12+656]
 mov rcx,[r12+120]
 shl rcx,2
 rep movsq
 mov rax,[r12+120]
 add [rbx+R_RETIRED_COUNT],rax
 mov rbx,[r12+8]
 lea rdi,[rbx+A_ROOT_DIGEST]
 lea rsi,[r12+160]
 mov ecx,4
 rep movsq
 lea rdi,[rbx+A_CHECKPOINT]
 lea rsi,[r12+192]
 mov ecx,4
 rep movsq
 mov rbp,[r12+16]
 mov rax,[rbp+HEADER+40]
 mov [rbx+A_GENERATION],rax
 mov rax,[rbp+HEADER+48]
 mov [rbx+A_EXPIRY],rax
 mov rax,[r12+56]
 mov [rbx+A_TIME],rax
 inc qword ptr [rbx+A_EVENTS]
 mov r13,[rbx+A_INITIAL]
 mov rax,[r12+80]
 mov [r13+32],rax
 mov qword ptr [r12+80],0
 mov rax,[r12+64]
 mov [r13+40],rax
 mov qword ptr [r12+64],0
 lea rdi,[r13+64]
 lea rsi,[r12+160]
 mov ecx,8
 rep movsq
 mov rax,[r12+56]
 mov [r13+128],rax
 mov rdi,[r12+104]
 call trnm_pq_release_drop@PLT
 mov rdi,[r12+112]
 call map_release
 jmp r_rotate_cleanup
r_rotate_history:
 mov eax,18
 jmp r_rotate_failure
r_rotate_clock:
 mov eax,9
 jmp r_rotate_failure
r_rotate_sequence:
 mov eax,7
 jmp r_rotate_failure
r_rotate_retired:
 mov eax,8
 jmp r_rotate_failure
r_rotate_argument:
 mov eax,104
 jmp r_rotate_failure
r_rotate_internal:
 mov eax,105
 jmp r_rotate_failure
r_rotate_allocation:
 mov eax,103
r_rotate_failure:
 mov [r12+96],rax
r_rotate_cleanup:
 mov rdi,[r12+64]
 call map_release
 mov rdi,[r12+72]
 call trnm_pq_release_drop@PLT
 mov rdi,[r12+80]
 call trnm_pq_release_drop@PLT
 cmp qword ptr [r12+96],0
 jne r_rotate_error_result
 xor eax,eax
 mov rdx,[r12+88]
 LEAVE 3224
r_rotate_error_result:
 mov rdi,[r12+88]
 call trnm_pq_rotation_drop
 mov rdi,[r12+96]
 call r_error
 LEAVE 3224

/* A fresh owned reconstruction, with no final-time expiry shortcut. Every
 * recorded event calls the actual state transition at its recorded owner time. */
PUBLIC trnm_pq_rotation_recover_pinned
 ENTER 104
 mov [r12],rdi
 mov [r12+8],rsi
 mov [r12+16],rdx
 mov [r12+24],rcx
 mov [r12+32],r8
 mov [r12+40],r9
 mov qword ptr [r12+48],0
 mov qword ptr [r12+56],0
 mov qword ptr [r12+64],0
 mov qword ptr [r12+72],0
 cmp r8,8192
 ja r_recover_history
 test r9,r9
 jz r_recover_argument
 test r8,r8
 jz r_recover_bootstrap
 test rcx,rcx
 jz r_recover_argument
r_recover_bootstrap:
 call trnm_pq_rotation_bootstrap_pinned
 test rax,rax
 jnz r_recover_direct_return
 mov [r12+48],rdx
 mov rdi,rdx
 call trnm_pq_rotation_kind
 cmp rax,1
 jne r_recover_bootstrap_error
r_recover_next:
 mov rax,[r12+56]
 cmp rax,[r12+32]
 jae r_recover_frontier
 imul rax,rax,56
 mov rbx,[r12+24]
 add rbx,rax
 cmp qword ptr [rbx],1
 je r_recover_rotation
 cmp qword ptr [rbx],2
 jne r_recover_argument
 cmp qword ptr [rbx+40],0
 jne r_recover_argument
 cmp qword ptr [rbx+48],0
 jne r_recover_argument
 mov rdi,[r12+48]
 mov rsi,[rbx+16]
 mov rdx,[rbx+24]
 mov rcx,[rbx+32]
 mov r8,[rbx+8]
 call trnm_pq_rotation_accept
 test rax,rax
 jnz r_recover_abi
 mov [r12+64],rdx
 mov rdi,rdx
 call trnm_pq_transition_kind@PLT
 cmp rax,3
 jne r_recover_release_error
 mov rdi,[r12+64]
 call trnm_pq_transition_drop@PLT
 mov qword ptr [r12+64],0
 jmp r_recover_advance
r_recover_rotation:
 mov rdi,[r12+48]
 mov rsi,[rbx+16]
 mov rdx,[rbx+24]
 mov rcx,[rbx+32]
 mov r8,[rbx+40]
 mov r9,[rbx+48]
 mov rax,[rbx+8]
 sub rsp,16
 mov [rsp],rax
 call trnm_pq_rotation_rotate_root
 add rsp,16
 test rax,rax
 jnz r_recover_abi
 mov [r12+64],rdx
 mov rdi,rdx
 call trnm_pq_rotation_kind
 cmp rax,2
 jne r_recover_owned_error
 mov rdi,[r12+64]
 call trnm_pq_rotation_drop
 mov qword ptr [r12+64],0
r_recover_advance:
 inc qword ptr [r12+56]
 jmp r_recover_next
r_recover_frontier:
 mov rdi,[r12+48]
 call trnm_pq_rotation_authority_checkpoint
 cmp rdx,32
 jne r_recover_internal
 mov rdi,rax
 mov rsi,[r12+40]
 call compare_bytes
 test rax,rax
 jnz r_recover_conflict
 xor eax,eax
 mov rdx,[r12+48]
 LEAVE 104
r_recover_release_error:
 mov rdi,[r12+64]
 call r_transition_error
 mov [r12+64],rdx
 mov [r12+72],rax
 jmp r_recover_owned_error
r_recover_abi:
 mov [r12+72],rax
 mov qword ptr [r12+64],0
 jmp r_recover_owned_error
r_recover_history:
 mov edi,18
 jmp r_recover_error
r_recover_argument:
 mov edi,104
 jmp r_recover_error
r_recover_internal:
 mov edi,105
 jmp r_recover_error
r_recover_conflict:
 mov edi,12
r_recover_error:
 call r_error
 mov [r12+64],rdx
 mov [r12+72],rax
r_recover_owned_error:
 mov rdi,[r12+48]
 call trnm_pq_rotation_drop
 mov rax,[r12+72]
 mov rdx,[r12+64]
 LEAVE 104
r_recover_bootstrap_error:
 xor eax,eax
 mov rdx,[r12+48]
r_recover_direct_return:
 LEAVE 104

PUBLIC trnm_pq_rotation_bytes
 test rdi,rdi
 jz r_empty_view
 movabs rax,R_MAGIC
 cmp [rdi],rax
 jne r_empty_view
 mov rax,[rdi+8]
 cmp rax,2
 je r_bytes_view
 cmp rax,3
 jne r_empty_view
r_bytes_view:
 lea rax,[rdi+R_HEADER]
 mov rdx,[rdi+24]
 ret
PUBLIC trnm_pq_rotation_error_code
 R_CHECK 255,r_zero
 mov rax,[rdi+48]
 ret
PUBLIC trnm_pq_rotation_error_display
 ENTER 24
 call trnm_pq_rotation_error_code
 test rax,rax
 jz r_display_argument
 cmp rax,24
 ja r_display_argument
 dec rax
 lea rbx,[rip+r_error_offsets]
 movsxd rcx,dword ptr [rbx+rax*4]
 add rbx,rcx
 xor ebp,ebp
r_display_length:
 cmp byte ptr [rbx+rbp],0
 je r_display_allocate
 inc rbp
 jmp r_display_length
r_display_allocate:
 mov edi,3
 lea rsi,[rbp+R_HEADER+21]
 call r_new
 test rax,rax
 jz r_display_allocation
 mov [r12],rax
 lea rcx,[rbp+21]
 mov [rax+24],rcx
 lea rdi,[rax+R_HEADER]
 lea rsi,[rip+r_error_prefix]
 mov ecx,21
 cld
 rep movsb
 mov rsi,rbx
 mov rcx,rbp
 rep movsb
 mov rdx,[r12]
 xor eax,eax
 LEAVE 24
r_display_argument:
 mov eax,104
 xor edx,edx
 LEAVE 24
r_display_allocation:
 mov eax,103
 xor edx,edx
 LEAVE 24

.section .rodata
r_error_prefix:
 .ascii "PQ release rejected: "
r_error_offsets:
 .long r_err1-r_error_offsets,r_err2-r_error_offsets,r_err3-r_error_offsets,r_err4-r_error_offsets
 .long r_err5-r_error_offsets,r_err6-r_error_offsets,r_err7-r_error_offsets,r_err8-r_error_offsets
 .long r_err9-r_error_offsets,r_err10-r_error_offsets,r_err11-r_error_offsets,r_err12-r_error_offsets
 .long r_err13-r_error_offsets,r_err14-r_error_offsets,r_err15-r_error_offsets,r_err16-r_error_offsets
 .long r_err17-r_error_offsets,r_err18-r_error_offsets,r_err19-r_error_offsets,r_err20-r_error_offsets
 .long r_err21-r_error_offsets,r_err22-r_error_offsets,r_err23-r_error_offsets,r_err24-r_error_offsets
r_err1:.asciz "InvalidThreshold"
r_err2:.asciz "InvalidKey"
r_err3:.asciz "InvalidRoot"
r_err4:.asciz "MissingRole"
r_err5:.asciz "CrossRoleKey"
r_err6:.asciz "RootPin"
r_err7:.asciz "RootSequence"
r_err8:.asciz "RetiredKey"
r_err9:.asciz "ClockRollback"
r_err10:.asciz "Expired"
r_err11:.asciz "WrongAuthority"
r_err12:.asciz "CheckpointConflict"
r_err13:.asciz "NotCurrent"
r_err14:.asciz "VersionRollback"
r_err15:.asciz "InvalidContent"
r_err16:.asciz "RollbackApproval"
r_err17:.asciz "UnpublishedActivation"
r_err18:.asciz "HistoryFull"
r_err19:.asciz "InsufficientSignatures"
r_err20:.asciz "DuplicateSigner"
r_err21:.asciz "UnknownSigner"
r_err22:.asciz "SignatureRejected"
r_err23:.asciz "BundleBinding"
r_err24:.asciz "InvalidBundle"
