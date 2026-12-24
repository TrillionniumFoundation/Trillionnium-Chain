/* Independent authoring reference. Delivered ELF object is emitted by HIA.
 * Complete original root validation / initial material / fresh bootstrap.
 * Immutable typed roots, actual native PQ verifier objects, private ownership. */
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

PUBLIC trnm_pq_release_kind
 test rdi,rdi
 jz scalar_zero
 movabs rax,MAGIC
 cmp [rdi],rax
 jne scalar_zero
 mov rax,[rdi+8]
 ret
scalar_zero:
 xor eax,eax
 ret

/* Canonical typed-map transport, before original business validation.
 * RLR1 version is the fixed 8-byte tag RLPROOT1. */
.type parse_role,@function
parse_role:
 ENTER 8
 mov rbx,rdi
 mov r13,rsi
 mov r14,rdx
 mov rax,r13
 sub rax,r14
 jc parse_role_bad
 cmp rax,10
 jb parse_role_bad
 mov r15,[rbx+r14+2]
 add r14,10
 xor ebp,ebp
parse_role_loop:
 test r15,r15
 jz parse_role_done
 mov rax,r13
 sub rax,r14
 jc parse_role_bad
 cmp rax,40
 jb parse_role_bad
 lea rdi,[rbx+r14]
 test rbp,rbp
 jz parse_role_key_ordered
 mov rsi,rbp
 mov edx,32
 call compare_bytes
 test rax,rax
 jle parse_role_bad
parse_role_key_ordered:
 lea rbp,[rbx+r14]
 mov rax,[rbp+32]
 add r14,40
 mov rcx,r13
 sub rcx,r14
 cmp rax,rcx
 ja parse_role_bad
 add r14,rax
 dec r15
 jmp parse_role_loop
parse_role_done:
 xor eax,eax
 mov rdx,r14
 LEAVE 8
parse_role_bad:
 mov eax,104
 xor edx,edx
 LEAVE 8

PUBLIC trnm_pq_release_root_from_rlr1
 ENTER 88
 mov [r12],rdi
 mov [r12+8],rsi
 mov qword ptr [r12+16],0
 test rdi,rdi
 jz root_transport_argument
 cmp rsi,106
 jb root_transport_argument
 mov edi,1
 call object_new
 test rax,rax
 jz root_transport_allocation
 mov [r12+16],rax
 lea rdi,[rax+HEADER]
 mov rsi,[r12]
 mov rdx,[r12+8]
 call memcpy@PLT
 mov rbx,rax
 movabs rax,0x31544f4f52504c52
 cmp [rbx],rax
 jne root_transport_argument
 mov rdi,rbx
 mov rsi,[r12+8]
 mov edx,88
 call parse_role
 test rax,rax
 jnz root_transport_argument
 mov r13,[r12+16]
 mov qword ptr [r13+64],88
 mov rax,[r12+8]
 sub rax,rdx
 cmp rax,8
 jb root_transport_argument
 mov r14,[rbx+rdx]
 cmp r14,4
 ja root_transport_argument
 mov [r13+104],r14
 lea r15,[rdx+8]
 xor ebp,ebp
root_transport_roles:
 test r14,r14
 jz root_transport_end
 cmp r15,[r12+8]
 jae root_transport_argument
 movzx eax,byte ptr [rbx+r15]
 inc r15
 cmp rax,rbp
 jbe root_transport_argument
 cmp rax,4
 ja root_transport_argument
 mov rbp,rax
 mov [r13+64+rax*8],r15
 mov rdi,rbx
 mov rsi,[r12+8]
 mov rdx,r15
 call parse_role
 test rax,rax
 jnz root_transport_argument
 mov r15,rdx
 dec r14
 jmp root_transport_roles
root_transport_end:
 cmp r15,[r12+8]
 jne root_transport_argument
 xor eax,eax
 mov rdx,[r12+16]
 LEAVE 88
root_transport_argument:
 mov qword ptr [r12+24],104
 jmp root_transport_cleanup
root_transport_allocation:
 mov qword ptr [r12+24],103
root_transport_cleanup:
 mov rdi,[r12+16]
 call trnm_pq_release_drop
 mov rax,[r12+24]
 xor edx,edx
 LEAVE 88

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

PUBLIC trnm_pq_release_drop
 test rdi,rdi
 jz map_release_zero
 movabs rax,MAGIC
 cmp [rdi],rax
 jne drop_bad
 push rbx
 mov rbx,rdi
 mov rax,[rbx+8]
 cmp rax,2
 je drop_children
 cmp rax,3
 jne drop_storage
drop_children:
 mov rdi,[rbx+32]
 call trnm_pq_release_drop
 mov rdi,[rbx+40]
 call map_release
drop_storage:
 mov rdi,rbx
 mov rsi,[rbx+16]
 call wipe_free
 pop rbx
 ret
drop_bad:
 mov eax,104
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

.type result_code,@function
result_code:
 cmp rdi,100
 jae result_abi
 push rbx
 mov rbx,rdi
 mov edi,255
 xor esi,esi
 call object_new
 test rax,rax
 jz result_code_allocation
 mov [rax+48],rbx
 mov rdx,rax
 xor eax,eax
 pop rbx
 ret
result_code_allocation:
 pop rbx
 mov eax,103
 xor edx,edx
 ret
result_abi:
 mov rax,rdi
 xor edx,edx
 ret

PUBLIC trnm_pq_release_root_signing_message
 ENTER 40
 mov [r12],rdi
 call trnm_pq_release_kind
 cmp rax,1
 jne root_message_argument
 mov rdi,[r12]
 xor esi,esi
 call validate_root
 test rax,rax
 jnz root_message_code
 mov [r12+8],rdx
 mov rdi,[r12]
 call encode_root_message
 mov [r12+16],rax
 mov [r12+24],rdx
 mov rdi,[r12+8]
 call map_release
 mov rax,[r12+16]
 mov rdx,[r12+24]
 LEAVE 40
root_message_argument:
 mov eax,104
root_message_code:
 mov rdi,rax
 call result_code
 LEAVE 40

PUBLIC trnm_pq_release_root_digest
 ENTER 40
 mov qword ptr [r12+8],0
 call trnm_pq_release_root_signing_message
 test rax,rax
 jnz root_digest_done
 mov [r12],rdx
 mov rdi,rdx
 call trnm_pq_release_kind
 cmp rax,4
 jne root_digest_business
 mov edi,5
 mov esi,32
 call object_new
 test rax,rax
 jz root_digest_allocation
 mov [r12+8],rax
 lea rdx,[rax+HEADER]
 mov rdi,[r12]
 mov rsi,[rdi+24]
 add rdi,HEADER
 call hash256
 test eax,eax
 jnz root_digest_internal
 mov qword ptr [r12+16],0
 jmp root_digest_cleanup
root_digest_business:
 xor eax,eax
 mov rdx,[r12]
 LEAVE 40
root_digest_allocation:
 mov qword ptr [r12+16],103
 jmp root_digest_cleanup
root_digest_internal:
 mov qword ptr [r12+16],105
root_digest_cleanup:
 mov rdi,[r12]
 call trnm_pq_release_drop
 cmp qword ptr [r12+16],0
 je root_digest_return
 mov rdi,[r12+8]
 call trnm_pq_release_drop
 mov qword ptr [r12+8],0
root_digest_return:
 mov rax,[r12+16]
 mov rdx,[r12+8]
root_digest_done:
 LEAVE 40

PUBLIC trnm_pq_release_initial_prepare_pinned
 ENTER 152
 mov [r12],rdi
 mov [r12+8],rsi
 mov [r12+16],rdx
 lea rdi,[r12+24]
 xor eax,eax
 mov ecx,16
 cld
 rep stosq
 mov rdi,[r12]
 call trnm_pq_release_kind
 cmp rax,1
 jne prepare_argument
 cmp qword ptr [r12+8],0
 je prepare_argument
 mov rdi,[r12]
 mov rsi,[r12+16]
 call validate_root
 test rax,rax
 jnz prepare_code
 mov [r12+24],rdx
 mov rdi,[r12]
 call encode_root_message
 test rax,rax
 jnz prepare_code
 mov [r12+32],rdx
 lea rdi,[rdx+HEADER]
 mov rsi,[rdx+24]
 lea rdx,[r12+104]
 call hash256
 test eax,eax
 jnz prepare_internal
 lea rdi,[r12+104]
 mov rsi,[r12+8]
 mov edx,32
 call compare_bytes
 test rax,rax
 jnz prepare_pin
 mov rbx,[r12]
 cmp qword ptr [rbx+HEADER+40],1
 jne prepare_pin
 mov rax,[rbx+HEADER+56]
 or rax,[rbx+HEADER+64]
 or rax,[rbx+HEADER+72]
 or rax,[rbx+HEADER+80]
 jnz prepare_pin
 mov rdi,rbx
 call clone_root
 test rax,rax
 jz prepare_allocation
 mov [r12+40],rax
 mov edi,2
 xor esi,esi
 call object_new
 test rax,rax
 jz prepare_allocation
 mov [r12+48],rax
 mov rdx,[r12+40]
 mov [rax+32],rdx
 mov qword ptr [r12+40],0
 mov rdx,[r12+24]
 mov [rax+40],rdx
 mov qword ptr [r12+24],0
 lea rdi,[rax+64]
 lea rsi,[r12+104]
 mov ecx,4
 cld
 rep movsq
 jmp prepare_cleanup
prepare_argument:
 mov eax,104
 jmp prepare_code
prepare_allocation:
 mov eax,103
 jmp prepare_code
prepare_internal:
 mov eax,105
 jmp prepare_code
prepare_pin:
 mov eax,6
prepare_code:
 mov [r12+56],rax
prepare_cleanup:
 mov rdi,[r12+24]
 call map_release
 mov rdi,[r12+32]
 call trnm_pq_release_drop
 mov rdi,[r12+40]
 call trnm_pq_release_drop
 cmp qword ptr [r12+56],0
 jne prepare_error
 xor eax,eax
 mov rdx,[r12+48]
 LEAVE 152
prepare_error:
 mov rdi,[r12+56]
 call result_code
 LEAVE 152

PUBLIC trnm_pq_release_initial_matches_root
 ENTER 40
 mov [r12],rdi
 mov [r12+8],rsi
 mov [r12+16],rdx
 call trnm_pq_release_kind
 cmp rax,2
 jne matches_no
 mov rdi,[r12+8]
 call trnm_pq_release_kind
 cmp rax,1
 jne matches_no
 cmp qword ptr [r12+16],0
 je matches_no
 mov rbx,[r12]
 lea rdi,[rbx+64]
 mov rsi,[r12+16]
 mov edx,32
 call compare_bytes
 test rax,rax
 jnz matches_no
 mov rbx,[r12]
 mov rbx,[rbx+32]
 mov rbp,[r12+8]
 mov rdx,[rbx+24]
 cmp rdx,[rbp+24]
 jne matches_no
 lea rdi,[rbx+HEADER]
 lea rsi,[rbp+HEADER]
 call compare_bytes
 test rax,rax
 sete al
 movzx eax,al
 LEAVE 40
matches_no:
 xor eax,eax
 LEAVE 40

/* Checkpoint is computed from actual message bytes and this initialization time. */
.type initial_checkpoint,@function
initial_checkpoint:
 ENTER 296
 mov [r12],rdi
 mov [r12+8],rsi
 mov [r12+16],rdx
 mov [r12+24],rcx
 lea rdi,[r12+64]
 lea rsi,[rip+checkpoint_domain]
 mov ecx,CHECKPOINT_DOMAIN_BYTES
 cld
 rep movsb
 xor eax,eax
 mov ecx,32
 rep stosb
 mov rax,[r12+16]
 bswap rax
 mov [rdi],rax
 mov rax,[r12+8]
 bswap rax
 mov [rdi+8],rax
 add rdi,16
 mov rsi,[r12]
 mov rcx,[r12+8]
 rep movsb
 lea rsi,[r12+64]
 sub rdi,rsi
 mov rsi,rdi
 lea rdi,[r12+64]
 mov rdx,[r12+24]
 call hash256
 mov [r12+32],rax
 lea rdi,[r12+64]
 mov ecx,232
 xor eax,eax
 rep stosb
 mov rax,[r12+32]
 LEAVE 296

.type authority_from_material,@function
authority_from_material:
 ENTER 88
 mov [r12],rdi
 mov [r12+8],rsi
 lea rdi,[r12+16]
 xor eax,eax
 mov ecx,9
 cld
 rep stosq
 mov rbx,[r12]
 mov rdi,[rbx+32]
 call clone_root
 test rax,rax
 jz authority_material_allocation
 mov [r12+16],rax
 mov edi,3
 xor esi,esi
 call object_new
 test rax,rax
 jz authority_material_allocation
 mov [r12+24],rax
 mov rdx,[r12+16]
 mov [rax+32],rdx
 mov qword ptr [r12+16],0
 mov rbx,[r12]
 mov rdx,[rbx+40]
 lock add qword ptr [rdx],1
 mov [rax+40],rdx
 mov rax,[r12+24]
 mov rcx,[r12+8]
 mov [rax+128],rcx
 mov rdi,[rax+32]
 call encode_root_message
 test rax,rax
 jnz authority_material_code
 mov [r12+32],rdx
 /* Matching material shares mathematical preparation only. Recompute and
  * recheck the initial pin at this public bootstrap, as the original does. */
 lea rdi,[rdx+HEADER]
 mov rsi,[rdx+24]
 mov rdx,[r12+24]
 add rdx,64
 call hash256
 test eax,eax
 jnz authority_material_internal
 mov rbx,[r12+24]
 lea rdi,[rbx+64]
 mov rsi,[r12]
 add rsi,64
 mov edx,32
 call compare_bytes
 test rax,rax
 jnz authority_material_pin
 mov rbx,[r12+24]
 mov rbx,[rbx+32]
 cmp qword ptr [rbx+HEADER+40],1
 jne authority_material_pin
 mov rax,[rbx+HEADER+56]
 or rax,[rbx+HEADER+64]
 or rax,[rbx+HEADER+72]
 or rax,[rbx+HEADER+80]
 jnz authority_material_pin
 mov rdx,[r12+32]
 lea rdi,[rdx+HEADER]
 mov rsi,[rdx+24]
 mov rdx,[r12+8]
 mov rcx,[r12+24]
 add rcx,96
 call initial_checkpoint
 test eax,eax
 jnz authority_material_internal
 jmp authority_material_cleanup
authority_material_allocation:
 mov eax,103
 jmp authority_material_code
authority_material_internal:
 mov eax,105
 jmp authority_material_code
authority_material_pin:
 mov eax,6
authority_material_code:
 mov [r12+40],rax
authority_material_cleanup:
 mov rdi,[r12+16]
 call trnm_pq_release_drop
 mov rdi,[r12+32]
 call trnm_pq_release_drop
 cmp qword ptr [r12+40],0
 je authority_material_return
 mov rdi,[r12+24]
 call trnm_pq_release_drop
 mov qword ptr [r12+24],0
authority_material_return:
 mov rax,[r12+40]
 test rax,rax
 jz authority_material_success
 mov rdi,rax
 call result_code
 LEAVE 88
authority_material_success:
 mov rdx,[r12+24]
 LEAVE 88

PUBLIC trnm_pq_release_bootstrap_pinned
 ENTER 40
 mov [r12],rdx
 call trnm_pq_release_initial_prepare_pinned
 test rax,rax
 jnz bootstrap_direct_return
 mov [r12+8],rdx
 mov rdi,rdx
 call trnm_pq_release_kind
 cmp rax,2
 jne bootstrap_direct_error
 mov rdi,[r12+8]
 mov rsi,[r12]
 call authority_from_material
 mov [r12+16],rax
 mov [r12+24],rdx
 mov rdi,[r12+8]
 call trnm_pq_release_drop
 mov rax,[r12+16]
 mov rdx,[r12+24]
bootstrap_direct_return:
 LEAVE 40
bootstrap_direct_error:
 xor eax,eax
 mov rdx,[r12+8]
 LEAVE 40

PUBLIC trnm_pq_release_bootstrap_pinned_with_material
 ENTER 56
 mov [r12],rdi
 mov [r12+8],rsi
 mov [r12+16],rdx
 mov [r12+24],rcx
 call trnm_pq_release_kind
 cmp rax,1
 jne bootstrap_with_argument
 mov rdi,[r12+24]
 call trnm_pq_release_kind
 cmp rax,2
 jne bootstrap_with_argument
 cmp qword ptr [r12+8],0
 je bootstrap_with_argument
 mov rdi,[r12]
 mov rsi,[r12+16]
 call validate_header
 test rax,rax
 jnz bootstrap_with_code
 mov rdi,[r12+24]
 mov rsi,[r12]
 mov rdx,[r12+8]
 call trnm_pq_release_initial_matches_root
 test rax,rax
 jz bootstrap_with_mismatch
 mov rdi,[r12+24]
 mov rsi,[r12+16]
 call authority_from_material
 LEAVE 56
bootstrap_with_mismatch:
 mov rdi,[r12]
 mov rsi,[r12+8]
 mov rdx,[r12+16]
 call trnm_pq_release_bootstrap_pinned
 test rax,rax
 jnz bootstrap_with_done
 mov [r12+32],rdx
 mov rdi,rdx
 call trnm_pq_release_kind
 cmp rax,3
 jne bootstrap_with_original_error
 mov rdi,[r12+32]
 call trnm_pq_release_drop
 mov eax,6
 jmp bootstrap_with_code
bootstrap_with_original_error:
 xor eax,eax
 mov rdx,[r12+32]
bootstrap_with_done:
 LEAVE 56
bootstrap_with_argument:
 mov eax,104
bootstrap_with_code:
 mov rdi,rax
 call result_code
 LEAVE 56

PUBLIC trnm_pq_release_root_rlr1
 mov r10d,1
 jmp payload_view
PUBLIC trnm_pq_release_message_bytes
 mov r10d,4
 jmp payload_view
PUBLIC trnm_pq_release_digest_bytes
 mov r10d,5
 jmp payload_view
PUBLIC trnm_pq_release_text_bytes
 mov r10d,6
payload_view:
 test rdi,rdi
 jz empty_view
 movabs r11,MAGIC
 cmp [rdi],r11
 jne empty_view
 cmp [rdi+8],r10
 jne empty_view
 lea rax,[rdi+HEADER]
 mov rdx,[rdi+24]
 ret
empty_view:
 xor eax,eax
 xor edx,edx
 ret

PUBLIC trnm_pq_release_authority_checkpoint
 mov r10d,96
 jmp authority_digest_view
PUBLIC trnm_pq_release_authority_root_digest
 mov r10d,64
authority_digest_view:
 test rdi,rdi
 jz empty_view
 movabs rax,MAGIC
 cmp [rdi],rax
 jne empty_view
 cmp qword ptr [rdi+8],3
 jne empty_view
 lea rax,[rdi+r10]
 mov edx,32
 ret
PUBLIC trnm_pq_release_authority_root_generation
 test rdi,rdi
 jz scalar_zero
 movabs rax,MAGIC
 cmp [rdi],rax
 jne scalar_zero
 cmp qword ptr [rdi+8],3
 jne scalar_zero
 mov rax,[rdi+32]
 mov rax,[rax+HEADER+40]
 ret
PUBLIC trnm_pq_release_authority_role_version
 test rdi,rdi
 jz scalar_zero
 movabs rax,MAGIC
 cmp [rdi],rax
 jne scalar_zero
 cmp qword ptr [rdi+8],3
 jne scalar_zero
 cmp rsi,1
 jb scalar_zero
 cmp rsi,4
 ja scalar_zero
 mov rax,[rdi+136+rsi*8]
 ret
PUBLIC trnm_pq_release_authority_current_content
 /* This component creates only original empty authorities. No accept/rotate API
  * is exported, so every fresh authority's current BTreeMap remains empty. */
 jmp empty_view
PUBLIC trnm_pq_release_error_code
 test rdi,rdi
 jz scalar_zero
 movabs rax,MAGIC
 cmp [rdi],rax
 jne scalar_zero
 cmp qword ptr [rdi+8],255
 jne scalar_zero
 mov rax,[rdi+48]
 ret
PUBLIC trnm_pq_release_error_display
 ENTER 24
 call trnm_pq_release_error_code
 cmp rax,1
 jb display_argument
 cmp rax,6
 ja display_argument
 dec rax
 lea rdx,[rip+error_offsets]
 movsxd rbx,dword ptr [rdx+rax*8]
 mov ebp,dword ptr [rdx+rax*8+4]
 lea rcx,[rip+error_strings]
 add rbx,rcx
 mov edi,6
 mov rsi,rbp
 call object_new
 test rax,rax
 jz display_allocation
 mov [r12],rax
 lea rdi,[rax+HEADER]
 mov rsi,rbx
 mov rdx,rbp
 call memcpy@PLT
 xor eax,eax
 mov rdx,[r12]
 LEAVE 24
display_argument:
 mov eax,104
 xor edx,edx
 LEAVE 24
display_allocation:
 mov eax,103
 xor edx,edx
 LEAVE 24

.section .rodata
profile: .ascii "TRNM/Release/PQ/ML-DSA-65/v1\0"
profile_end:
.if PROFILE_BYTES != profile_end-profile
.error "profile constant differs from original domain bytes"
.endif
checkpoint_domain: .ascii "TRNM/Release/PQ/Checkpoint/v1\0"
checkpoint_domain_end:
.if CHECKPOINT_DOMAIN_BYTES != checkpoint_domain_end-checkpoint_domain
.error "checkpoint constant differs from original domain bytes"
.endif
error_offsets:
 .long err1-error_strings,err1end-err1
 .long err2-error_strings,err2end-err2
 .long err3-error_strings,err3end-err3
 .long err4-error_strings,err4end-err4
 .long err5-error_strings,err5end-err5
 .long err6-error_strings,err6end-err6
error_strings:
err1: .ascii "PQ release rejected: InvalidThreshold"
err1end:
err2: .ascii "PQ release rejected: InvalidKey"
err2end:
err3: .ascii "PQ release rejected: InvalidRoot"
err3end:
err4: .ascii "PQ release rejected: MissingRole"
err4end:
err5: .ascii "PQ release rejected: CrossRoleKey"
err5end:
err6: .ascii "PQ release rejected: RootPin"
err6end:
.section .note.GNU-stack,"",@progbits
