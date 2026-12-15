/* Native rotation reference. Shared primitives are copied byte-for-byte
 * from the independently pinned, unchanged initial-root owner. */
.intel_syntax noprefix
.text
.set MAGIC,0x3130494e49353650
.set HEADER,256
.set MAP_BYTES,3968
.set MAP_GENERATION,3296
.set MAP_TAG,3304
.set MAP_CACHE,3328
.set PREPARED_TAG,0x313050414d353650
.set MAP_IDS,656
.set MAP_ROLES,3216
.set PROFILE_BYTES,29
.set ROOT_MESSAGE_BYTES,94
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

/* All comparison and policy remain in the native owner. */
.type compare_bytes,@function
compare_bytes:
 xor eax,eax
 xor ecx,ecx
compare_loop:
 cmp rcx,rdx
 jae compare_done
 movzx r8d,byte ptr [rdi+rcx]
 movzx r9d,byte ptr [rsi+rcx]
 cmp r8d,r9d
 jb compare_less
 ja compare_more
 inc rcx
 jmp compare_loop
compare_less:
 mov rax,-1
 ret
compare_more:
 mov eax,1
compare_done:
 ret

.type object_new,@function
object_new:
 push rbx
 push rbp
 sub rsp,8
 mov rbx,rdi
 mov rbp,rsi
 add rsi,HEADER
 jc object_new_bad
 js object_new_bad
 mov rdi,rsi
 call malloc@PLT
 test rax,rax
 jz object_new_done
 mov r8,rax
 mov rdi,rax
 xor eax,eax
 mov ecx,HEADER/8
 cld
 rep stosq
 movabs rax,MAGIC
 mov [r8],rax
 mov [r8+8],rbx
 lea rax,[rbp+HEADER]
 mov [r8+16],rax
 mov [r8+24],rbp
 mov rax,r8
 jmp object_new_done
object_new_bad:
 xor eax,eax
object_new_done:
 add rsp,8
 pop rbp
 pop rbx
 ret

.type wipe_free,@function
wipe_free:
 test rdi,rdi
 jz wipe_free_done
 push rbx
 mov rbx,rdi
 mov rcx,rsi
 xor eax,eax
 cld
 rep stosb
 mov rdi,rbx
 call free@PLT
 pop rbx
wipe_free_done:
 xor eax,eax
 ret

.type clone_root,@function
clone_root:
 push rbx
 mov rbx,rdi
 mov rsi,[rbx+24]
 mov edi,1
 call object_new
 test rax,rax
 jz clone_root_done
 mov rdi,rax
 mov rsi,rbx
 mov rdx,[rbx+16]
 call memcpy@PLT
clone_root_done:
 pop rbx
 ret

.type map_release,@function
map_release:
 test rdi,rdi
 jz map_release_zero
 lock sub qword ptr [rdi],1
 jnz map_release_zero
 push rbx
 push rbp
 sub rsp,8
 mov rbx,rdi
 xor ebp,ebp
map_release_loop:
 cmp rbp,[rbx+8]
 jae map_release_free
 mov rdi,[rbx+MAP_CACHE+rbp*8]
 call trnm_prepared_cache_drop
 mov rdi,[rbx+16+rbp*8]
 call trnm_pq_drop@PLT
 inc rbp
 jmp map_release_loop
map_release_free:
 mov rdi,rbx
 mov esi,MAP_BYTES
 call wipe_free
 add rsp,8
 pop rbp
 pop rbx
map_release_zero:
 xor eax,eax
 ret

/* Original header validation, before any key preparation. */
.type validate_header,@function
validate_header:
 lea rax,[rdi+HEADER]
 mov rcx,[rax+8]
 or rcx,[rax+16]
 or rcx,[rax+24]
 or rcx,[rax+32]
 jz header_bad
 cmp qword ptr [rax+40],0
 je header_bad
 cmp [rax+48],rsi
 jbe header_bad
 xor eax,eax
 ret
header_bad:
 mov eax,3
 ret

/* Return code / actual owned verifier map. Every role is fully prepared
 * before cross-role duplicate checks, matching the original BTreeMap path. */
.type validate_root,@function
validate_root:
 ENTER 120
 mov [r12],rdi
 mov [r12+8],rsi
 mov qword ptr [r12+16],0
 mov qword ptr [r12+80],0
 call validate_header
 test rax,rax
 jnz validate_root_unallocated
 mov edi,MAP_BYTES
 call malloc@PLT
 test rax,rax
 jz validate_root_allocation
 mov [r12+16],rax
 mov rdi,rax
 xor eax,eax
 mov ecx,MAP_BYTES/8
 cld
 rep stosq
 mov rax,[r12+16]
 mov qword ptr [rax],1
 mov rbx,[r12]
 mov rcx,[rbx+HEADER+40]
 mov [rax+MAP_GENERATION],rcx
 movabs rcx,PREPARED_TAG
 mov [rax+MAP_TAG],rcx
 mov qword ptr [r12+24],0
validate_root_role:
 mov rbx,[r12]
 mov r13,[r12+16]
 mov r14,[r12+24]
 test r14,r14
 jz validate_root_role_present
 cmp qword ptr [rbx+104],4
 jne validate_root_missing
validate_root_role_present:
 mov r15,[rbx+64+r14*8]
 test r15,r15
 jz validate_root_missing
 lea r15,[rbx+HEADER+r15]
 mov [r12+32],r15
 mov rax,[r15+2]
 test rax,rax
 jz validate_root_threshold
 cmp rax,16
 ja validate_root_threshold
 movzx ecx,word ptr [r15]
 test ecx,ecx
 jz validate_root_threshold
 cmp rcx,rax
 ja validate_root_threshold
 mov [r12+40],rax
 mov qword ptr [r12+48],0
 add r15,10
 mov [r12+56],r15
 mov rax,[r13+8]
 mov [r12+64],rax
 mov rcx,r14
 shl rcx,4
 mov [r13+MAP_ROLES+rcx],rax
 mov rax,[r12+40]
 mov [r13+MAP_ROLES+rcx+8],rax
validate_root_key:
 mov rax,[r12+48]
 cmp rax,[r12+40]
 jae validate_root_cross_begin
 mov rbp,[r12+56]
 lea rdi,[rbp+40]
 mov rsi,[rbp+32]
 mov rdx,rbp
 call trnm_pq_verifier_from_pinned_spki@PLT
 mov [r12+80],rdx
 test rax,rax
 jnz validate_root_failure
 test rdx,rdx
 jz validate_root_internal
 mov rdi,rdx
 call trnm_pq_kind@PLT
 cmp rax,3
 jne validate_root_invalid_key
 mov rsi,[r12+16]
 mov rdi,[r12+80]
 mov rdx,[rsi+8]
 mov rcx,[rsi+MAP_GENERATION]
 call trnm_prepared_cache_new
 test rax,rax
 jnz validate_root_failure
 mov r13,[r12+16]
 mov rcx,[r13+8]
 mov [r13+MAP_CACHE+rcx*8],rdx
 mov rax,[r12+80]
 mov [r13+16+rcx*8],rax
 mov qword ptr [r12+80],0
 mov rax,rcx
 shl rax,5
 lea rdi,[r13+MAP_IDS+rax]
 mov rsi,[r12+56]
 mov ecx,4
 cld
 rep movsq
 inc qword ptr [r13+8]
 mov rax,[r12+56]
 mov rcx,[rax+32]
 lea rax,[rax+rcx+40]
 mov [r12+56],rax
 inc qword ptr [r12+48]
 jmp validate_root_key
validate_root_cross_begin:
 mov r14,[r12+64]
validate_root_cross_outer:
 mov r13,[r12+16]
 cmp r14,[r13+8]
 jae validate_root_next
 xor ebp,ebp
validate_root_cross_inner:
 cmp rbp,[r12+64]
 jae validate_root_cross_advance
 mov rax,r14
 shl rax,5
 lea rdi,[r13+MAP_IDS+rax]
 mov rax,rbp
 shl rax,5
 lea rsi,[r13+MAP_IDS+rax]
 mov edx,32
 call compare_bytes
 test rax,rax
 jz validate_root_cross
 inc rbp
 jmp validate_root_cross_inner
validate_root_cross_advance:
 inc r14
 jmp validate_root_cross_outer
validate_root_next:
 inc qword ptr [r12+24]
 cmp qword ptr [r12+24],5
 jb validate_root_role
 xor eax,eax
 mov rdx,[r12+16]
 LEAVE 120
validate_root_threshold:
 mov eax,1
 jmp validate_root_failure
validate_root_invalid_key:
 mov eax,2
 jmp validate_root_failure
validate_root_missing:
 mov eax,4
 jmp validate_root_failure
validate_root_cross:
 mov eax,5
 jmp validate_root_failure
validate_root_internal:
 mov eax,105
 jmp validate_root_failure
validate_root_allocation:
 mov eax,103
 jmp validate_root_unallocated
validate_root_failure:
 mov [r12+88],rax
 mov rdi,[r12+80]
 test rdi,rdi
 jz validate_root_drop_map
 call trnm_pq_drop@PLT
validate_root_drop_map:
 mov rdi,[r12+16]
 call map_release
 mov rax,[r12+88]
validate_root_unallocated:
 xor edx,edx
 LEAVE 120

/* Serialize one already validated role: exact original BE counts and widths. */
.type encode_role,@function
encode_role:
 mov r10,rdi
 mov r11,rsi
 mov ax,[r10]
 rol ax,8
 mov [r11],ax
 mov r8,[r10+2]
 mov rax,r8
 bswap rax
 mov [r11+2],rax
 add r10,10
 add r11,10
encode_role_loop:
 test r8,r8
 jz encode_role_done
 mov rsi,r10
 mov rdi,r11
 mov ecx,32
 cld
 rep movsb
 mov r9,[r10+32]
 mov rax,r9
 bswap rax
 mov [rdi],rax
 add rdi,8
 lea rsi,[r10+40]
 mov rcx,r9
 rep movsb
 mov r11,rdi
 lea r10,[r10+r9+40]
 dec r8
 jmp encode_role_loop
encode_role_done:
 mov rax,r11
 ret

/* Exact root message from a successfully validated immutable root. */
.type encode_root_message,@function
encode_root_message:
 ENTER 120
 mov [r12],rdi
 lea rdi,[r12+8]
 xor eax,eax
 mov ecx,14
 cld
 rep stosq
 mov rbx,[r12]
 mov rax,[rbx+24]
 add rax,PROFILE_BYTES+1
 jc encode_root_allocation
 js encode_root_allocation
 mov [r12+16],rax
 mov rdi,rax
 call malloc@PLT
 test rax,rax
 jz encode_root_allocation
 mov [r12+8],rax
 mov qword ptr [rax],0
 mov qword ptr [rax+8],128
 lea rdi,[rax+16]
 lea rsi,[rip+profile]
 mov edx,PROFILE_BYTES
 call memcpy@PLT
 add rax,PROFILE_BYTES
 mov byte ptr [rax],0
 inc rax
 mov rdi,rax
 mov rbx,[r12]
 lea rsi,[rbx+HEADER+8]
 mov ecx,32
 rep movsb
 mov rax,[rbx+HEADER+40]
 bswap rax
 mov [rdi],rax
 mov rax,[rbx+HEADER+48]
 bswap rax
 mov [rdi+8],rax
 add rdi,16
 lea rsi,[rbx+HEADER+56]
 mov ecx,32
 rep movsb
 mov [r12+56],rdi
 mov qword ptr [r12+64],0
encode_root_role:
 mov rbx,[r12]
 mov rcx,[r12+64]
 mov rdi,[rbx+64+rcx*8]
 lea rdi,[rbx+HEADER+rdi]
 mov rsi,[r12+56]
 test rcx,rcx
 jz encode_root_call_role
 mov [rsi],cl
 inc rsi
encode_root_call_role:
 call encode_role
 mov [r12+56],rax
 inc qword ptr [r12+64]
 cmp qword ptr [r12+64],5
 jb encode_root_role
 mov rax,[r12+8]
 add rax,[r12+16]
 cmp rax,[r12+56]
 jne encode_root_internal
 mov edi,131232
 call malloc@PLT
 test rax,rax
 jz encode_root_allocation
 mov [r12+24],rax
 mov edi,4
 mov esi,ROOT_MESSAGE_BYTES
 call object_new
 test rax,rax
 jz encode_root_allocation
 mov [r12+32],rax
 lea rdi,[rax+HEADER]
 lea rsi,[rip+profile]
 mov edx,PROFILE_BYTES
 call memcpy@PLT
 add rax,PROFILE_BYTES
 mov byte ptr [rax],0
 lea rdx,[rax+1]
 mov rdi,[r12+8]
 mov rsi,[r12+16]
 mov ecx,64
 mov r8,[r12+24]
 mov r9d,131232
 call trnm_pq_release_sha512_private
 test eax,eax
 jnz encode_root_internal
 jmp encode_root_cleanup
encode_root_allocation:
 mov qword ptr [r12+40],103
 jmp encode_root_cleanup
encode_root_internal:
 mov qword ptr [r12+40],105
encode_root_cleanup:
 mov rdi,[r12+8]
 mov rsi,[r12+16]
 call wipe_free
 mov rdi,[r12+24]
 mov esi,131232
 call wipe_free
 cmp qword ptr [r12+40],0
 je encode_root_return
 mov rdi,[r12+32]
 call trnm_pq_release_drop
 mov qword ptr [r12+32],0
encode_root_return:
 mov rax,[r12+40]
 mov rdx,[r12+32]
 LEAVE 120

.type hash256,@function
hash256:
 ENTER 1096
 mov ecx,32
 mov r8,r12
 mov r9d,1088
 call trnm_pq_release_sha256_private
 cmp eax,32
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

/* New owner: a genuine transition authority plus all retired key IDs. */
.text
.set R_MAGIC,0x3130544f52353650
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
 mov [r12+56],r8
 mov qword ptr [r12+32],0
r_verify_next:
 mov rbx,[r12+32]
 cmp rbx,[r12+16]
 jae r_verify_success
 mov rax,[r12+24]
 mov rsi,[rax+rbx*8]
 mov rdi,[r12+56]
 mov rdx,[r12]
 mov ecx,ROOT_MESSAGE_BYTES
 imul rax,rbx,48
 add rax,[r12+8]
 mov r8,[rax+32]
 mov r9d,3309
 call trnm_prepared_map_verify
 cmp rax,1
 je r_verify_rejected
 test rax,rax
 jnz r_verify_done
 inc qword ptr [r12+32]
 jmp r_verify_next
r_verify_rejected:
 mov eax,22
r_verify_done:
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
 mov r8,[r12+112]
 call r_verify
 test rax,rax
 jnz r_rotate_failure
 mov rdi,[r12+72]
 add rdi,HEADER
 mov rsi,[r12+40]
 mov rdx,[r12+48]
 lea rcx,[r12+528]
 mov r8,[r12+64]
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

.section .rodata
profile: .ascii "TRNM/Release/PQ/ML-DSA-65/v1\0"
checkpoint_domain: .ascii "TRNM/Release/PQ/Checkpoint/v1\0"
.section .note.GNU-stack,"",@progbits
