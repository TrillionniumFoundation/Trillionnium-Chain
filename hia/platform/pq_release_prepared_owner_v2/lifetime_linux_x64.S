/* Authored SysV x86-64 ownership transport, independently compared with as.
 * The linked object is emitted by the actual HIA lifetime_emitter.hepta.
 * Reference behavior: frozen prepared_owner_v1/lifetime.c. No C object is used.
 * Real map/cache/slot/generation bindings precede each native signature call.
 */
.intel_syntax noprefix
.text
.set MAP_BYTES,3968
.set MAP_IDS,656
.set MAP_ROLES,3216
.set MAP_GENERATION,3296
.set MAP_TAG_AT,3304
.set MAP_CACHE,3328
.set MAP_MAX,80
.set MAP_TAG,0x313050414d353650
.set CACHE_TAG,0x3130434143353650
.set CACHE_PREPARED,40
.set CACHE_BYTES,36992
.set CACHE_TOTAL,37032
.set WORK_BYTES,32768
.set SPKI_BYTES,1974
.set SIG_BYTES,3309
.set MESSAGE_MAX,184
.set QUORUM_HEADER,232
.set KEY_ROW,2006
.set SIG_ROW,4130

.hidden trnm_bundle_v1_cache_prepare
.hidden trnm_bundle_v1_cached_verify
.hidden trnm_bundle_v1_selection
.hidden trnm_prepared_cache_new
.hidden trnm_prepared_cache_drop
.hidden trnm_prepared_map_verify
.hidden trnm_prepared_callback_verify

/* Six saved registers preserve RSP mod16=8; amount is 8 mod16. */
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

/* Only RAX changes. Refcount is the real atomic owner word, read immutably. */
.type .Lp2_valid_map,@function
.Lp2_valid_map:
 test rdi,rdi
 jz .Lp2_map_no
 movabs rax,MAP_TAG
 cmp [rdi+MAP_TAG_AT],rax
 jne .Lp2_map_no
 cmp qword ptr [rdi],0
 je .Lp2_map_no
 cmp qword ptr [rdi+8],MAP_MAX
 ja .Lp2_map_no
 cmp qword ptr [rdi+MAP_GENERATION],0
 je .Lp2_map_no
 mov eax,1
 ret
.Lp2_map_no:
 xor eax,eax
 ret
.size .Lp2_valid_map,.-.Lp2_valid_map

/* slot_cache(map, slot), with all five private owner bindings. */
.type .Lp2_slot_cache,@function
.Lp2_slot_cache:
 sub rsp,8
 call .Lp2_valid_map
 add rsp,8
 test eax,eax
 jz .Lp2_slot_no
 cmp rsi,[rdi+8]
 jae .Lp2_slot_no
 mov rax,[rdi+MAP_CACHE+rsi*8]
 test rax,rax
 jz .Lp2_slot_no
 movabs rdx,CACHE_TAG
 cmp [rax],rdx
 jne .Lp2_slot_no
 cmp [rax+8],rdi
 jne .Lp2_slot_no
 cmp [rax+24],rsi
 jne .Lp2_slot_no
 mov r8,[rdi+MAP_GENERATION]
 cmp [rax+32],r8
 jne .Lp2_slot_no
 mov r8,[rdi+16+rsi*8]
 cmp [rax+16],r8
 jne .Lp2_slot_no
 ret
.Lp2_slot_no:
 xor eax,eax
 ret
.size .Lp2_slot_cache,.-.Lp2_slot_cache

/* Overflow-safe unsigned interval comparison, output bool in EAX.
 * RDI=a, RSI=n, RDX=b, RCX=m. Clobbers R8/R9. */
.type .Lp2_disjoint,@function
.Lp2_disjoint:
 mov r8,rdi
 add r8,rsi
 jc .Lp2_disjoint_no
 mov r9,rdx
 add r9,rcx
 jc .Lp2_disjoint_no
 cmp r8,rdx
 jbe .Lp2_disjoint_yes
 cmp r9,rdi
 ja .Lp2_disjoint_no
.Lp2_disjoint_yes:
 mov eax,1
 ret
.Lp2_disjoint_no:
 xor eax,eax
 ret
.size .Lp2_disjoint,.-.Lp2_disjoint

/* Returns the actual two-word SysV cache_result: RAX=status, RDX=cache.
 * Packet [80,2094); zeroed native work [2096,34864). */
.globl trnm_prepared_cache_new
.type trnm_prepared_cache_new,@function
trnm_prepared_cache_new:
 ENTER 34872
 mov [r12],rdi
 mov [r12+8],rsi
 mov [r12+16],rdx
 mov [r12+24],rcx
 mov rdi,rsi
 call .Lp2_valid_map
 test eax,eax
 jz .Lp2_new_bad
 mov rbx,[r12+8]
 mov rax,[r12+16]
 cmp rax,[rbx+8]
 jne .Lp2_new_bad
 cmp rax,MAP_MAX
 jae .Lp2_new_bad
 mov rax,[r12+24]
 cmp rax,[rbx+MAP_GENERATION]
 jne .Lp2_new_bad
 mov rdi,[r12]
 call trnm_pq_kind@PLT
 cmp rax,3
 jne .Lp2_new_bad
 mov rdi,[r12]
 call trnm_pq_key_public_spki@PLT
 mov [r12+40],rax
 mov [r12+48],rdx
 mov rdi,[r12]
 call trnm_pq_key_public_key_id@PLT
 mov [r12+56],rax
 mov [r12+64],rdx
 cmp qword ptr [r12+48],SPKI_BYTES
 jne .Lp2_new_bad
 cmp rdx,32
 jne .Lp2_new_bad
 cmp qword ptr [r12+40],0
 je .Lp2_new_bad
 test rax,rax
 jz .Lp2_new_bad
 mov edi,1
 mov esi,CACHE_TOTAL
 call calloc@PLT
 test rax,rax
 jz .Lp2_new_alloc
 mov [r12+32],rax
 lea rdi,[r12+2096]
 mov ecx,WORK_BYTES
 xor eax,eax
 cld
 rep stosb
 movabs rax,0x3150455250353650
 mov [r12+80],rax
 lea rdi,[r12+88]
 mov rsi,[r12+56]
 mov edx,32
 call memcpy@PLT
 lea rdi,[r12+120]
 mov rsi,[r12+40]
 mov edx,SPKI_BYTES
 call memcpy@PLT
 lea rdi,[r12+80]
 mov esi,2014
 mov rdx,[r12+32]
 add rdx,CACHE_PREPARED
 mov ecx,CACHE_BYTES
 lea r8,[r12+2096]
 mov r9d,WORK_BYTES
 call trnm_bundle_v1_cache_prepare
 mov [r12+72],rax
 lea rdi,[r12+80]
 mov ecx,2014
 xor eax,eax
 cld
 rep stosb
 lea rdi,[r12+2096]
 mov ecx,WORK_BYTES
 rep stosb
 cmp qword ptr [r12+72],0
 jne .Lp2_new_discard
 mov rdx,[r12+32]
 movabs rax,CACHE_TAG
 mov [rdx],rax
 mov rax,[r12+8]
 mov [rdx+8],rax
 mov rax,[r12]
 mov [rdx+16],rax
 mov rax,[r12+16]
 mov [rdx+24],rax
 mov rax,[r12+24]
 mov [rdx+32],rax
 xor eax,eax
 LEAVE 34872
.Lp2_new_discard:
 mov rdi,[r12+32]
 mov ecx,CACHE_TOTAL
 xor eax,eax
 cld
 rep stosb
 mov rdi,[r12+32]
 call free@PLT
.Lp2_new_bad:
 mov eax,105
 xor edx,edx
 LEAVE 34872
.Lp2_new_alloc:
 mov eax,103
 xor edx,edx
 LEAVE 34872
.size trnm_prepared_cache_new,.-trnm_prepared_cache_new

.globl trnm_prepared_cache_drop
.type trnm_prepared_cache_drop,@function
trnm_prepared_cache_drop:
 test rdi,rdi
 jz .Lp2_drop_done
 push rbx
 mov rbx,rdi
 mov ecx,CACHE_TOTAL
 xor eax,eax
 cld
 rep stosb
 mov rdi,rbx
 call free@PLT
 pop rbx
.Lp2_drop_done:
 ret
.size trnm_prepared_cache_drop,.-trnm_prepared_cache_drop

/* Real cached HIA equations for one exact borrowed message and signature.
 * Packet [96,3645); work [3648,36416). No success cache is retained. */
.globl trnm_prepared_map_verify
.type trnm_prepared_map_verify,@function
trnm_prepared_map_verify:
 ENTER 36424
 mov [r12],rdi
 mov [r12+8],rsi
 mov [r12+16],rdx
 mov [r12+24],rcx
 mov [r12+32],r8
 mov [r12+40],r9
 call .Lp2_valid_map
 test eax,eax
 jz .Lp2_verify_bad
 cmp qword ptr [r12+8],0
 je .Lp2_verify_bad
 cmp qword ptr [r12+16],0
 je .Lp2_verify_bad
 cmp qword ptr [r12+32],0
 je .Lp2_verify_bad
 cmp qword ptr [r12+24],94
 je .Lp2_verify_length
 cmp qword ptr [r12+24],MESSAGE_MAX
 jne .Lp2_verify_bad
.Lp2_verify_length:
 cmp qword ptr [r12+40],SIG_BYTES
 jne .Lp2_verify_bad
 mov rbx,[r12]
 mov rdx,[r12+8]
 xor ecx,ecx
.Lp2_verify_find:
 cmp rcx,[rbx+8]
 jae .Lp2_verify_slot
 cmp [rbx+16+rcx*8],rdx
 je .Lp2_verify_slot
 inc rcx
 jmp .Lp2_verify_find
.Lp2_verify_slot:
 mov [r12+64],rcx
 mov rdi,rbx
 mov rsi,rcx
 call .Lp2_slot_cache
 test rax,rax
 jz .Lp2_verify_bad
 mov [r12+48],rax
 mov rdi,[r12+8]
 call trnm_pq_key_public_key_id@PLT
 cmp rdx,32
 jne .Lp2_verify_bad
 test rax,rax
 jz .Lp2_verify_bad
 mov [r12+56],rax
 mov rdi,rax
 mov rcx,[r12+64]
 shl rcx,5
 lea rsi,[rbx+MAP_IDS+rcx]
 mov edx,32
 call memcmp@PLT
 test eax,eax
 jnz .Lp2_verify_bad
 lea rdi,[r12+3648]
 mov ecx,WORK_BYTES
 xor eax,eax
 cld
 rep stosb
 movabs rax,0x3159465256353650
 mov [r12+96],rax
 lea rdi,[r12+104]
 mov rsi,[r12+56]
 mov edx,32
 call memcpy@PLT
 mov rax,[r12+40]
 mov [r12+136],rax
 mov rax,[r12+24]
 mov [r12+144],rax
 lea rdi,[r12+152]
 mov rsi,[r12+32]
 mov edx,SIG_BYTES
 call memcpy@PLT
 lea rdi,[r12+3461]
 mov rsi,[r12+16]
 mov rdx,[r12+24]
 call memcpy@PLT
 mov rdi,[r12+48]
 add rdi,CACHE_PREPARED
 mov esi,CACHE_BYTES
 lea rdx,[r12+96]
 mov rcx,[r12+24]
 add rcx,3365
 lea r8,[r12+3648]
 mov r9d,WORK_BYTES
 call trnm_bundle_v1_cached_verify
 mov [r12+72],rax
 lea rdi,[r12+96]
 mov ecx,3549
 xor eax,eax
 cld
 rep stosb
 lea rdi,[r12+3648]
 mov ecx,WORK_BYTES
 rep stosb
 mov rax,[r12+72]
 test rax,rax
 jz .Lp2_verify_done
 mov rdx,rax
 shr rdx,32
 jnz .Lp2_verify_bad
 cmp rax,9
 je .Lp2_verify_bad
 cmp rax,100
 je .Lp2_verify_bad
 cmp rax,102
 je .Lp2_verify_bad
 mov eax,1
 jmp .Lp2_verify_done
.Lp2_verify_bad:
 mov eax,105
.Lp2_verify_done:
 LEAVE 36424
.size trnm_prepared_map_verify,.-trnm_prepared_map_verify

/* Same-call selected rows all reach map_verify; never threshold-shortcut. */
.globl trnm_prepared_callback_verify
.type trnm_prepared_callback_verify,@function
trnm_prepared_callback_verify:
 ENTER 248
 mov [r12],rdi
 mov [r12+8],rsi
 mov [r12+16],rdx
 mov [r12+24],rcx
 mov [r12+32],r8
 call .Lp2_valid_map
 test eax,eax
 jz .Lp2_callback_bad
 cmp qword ptr [r12+8],0
 je .Lp2_callback_bad
 cmp qword ptr [r12+16],QUORUM_HEADER
 jb .Lp2_callback_bad
 lea rdi,[r12+112]
 mov ecx,128
 xor eax,eax
 cld
 rep stosb
 mov rdi,[r12+8]
 mov rsi,[r12+16]
 lea rdx,[r12+112]
 mov ecx,128
 mov r8,[r12+24]
 mov r9,[r12+32]
 call trnm_bundle_v1_selection
 test rax,rax
 jnz .Lp2_callback_done
 mov rbx,[r12]
 mov rbp,[r12+8]
 movzx eax,word ptr [rbp]
 mov [r12+40],rax
 movzx edx,word ptr [rbp+2]
 mov [r12+48],rdx
 mov rcx,[rbx+MAP_ROLES+16]
 mov [r12+56],rcx
 mov rsi,[rbx+MAP_ROLES+24]
 mov [r12+64],rsi
 cmp rax,rsi
 jne .Lp2_callback_bad
 cmp rax,16
 ja .Lp2_callback_bad
 cmp rdx,16
 ja .Lp2_callback_bad
 mov rdx,[rbx+8]
 cmp rcx,rdx
 ja .Lp2_callback_bad
 sub rdx,rcx
 cmp rsi,rdx
 ja .Lp2_callback_bad
 mov rax,[rbp+40]
 cmp rax,[rbx+MAP_GENERATION]
 jne .Lp2_callback_bad
 mov qword ptr [r12+72],0
.Lp2_callback_loop:
 mov rcx,[r12+72]
 cmp rcx,[r12+48]
 jae .Lp2_callback_success
 mov rax,[r12+112+rcx*8]
 mov [r12+80],rax
 cmp rax,264
 jb .Lp2_callback_bad
 sub rax,264
 xor edx,edx
 mov ecx,KEY_ROW
 div rcx
 test rdx,rdx
 jnz .Lp2_callback_bad
 cmp rax,[r12+64]
 jae .Lp2_callback_bad
 mov rcx,[r12+80]
 cmp rcx,[r12+16]
 ja .Lp2_callback_bad
 mov rdx,[r12+16]
 sub rdx,rcx
 cmp rdx,SPKI_BYTES
 jb .Lp2_callback_bad
 add rax,[r12+56]
 mov [r12+88],rax
 mov rdi,[rbx+16+rax*8]
 mov [r12+96],rdi
 call trnm_pq_key_public_spki@PLT
 cmp rdx,SPKI_BYTES
 jne .Lp2_callback_bad
 test rax,rax
 jz .Lp2_callback_bad
 mov rdi,rax
 mov rsi,[r12+80]
 add rsi,rbp
 mov edx,SPKI_BYTES
 call memcmp@PLT
 test eax,eax
 jnz .Lp2_callback_bad
 mov rdi,[r12+88]
 shl rdi,5
 lea rdi,[rbx+MAP_IDS+rdi]
 mov rsi,[r12+80]
 lea rsi,[rbp+rsi-32]
 mov edx,32
 call memcmp@PLT
 test eax,eax
 jnz .Lp2_callback_bad
 imul rax,qword ptr [r12+40],KEY_ROW
 imul rdx,qword ptr [r12+72],SIG_ROW
 lea rax,[rax+rdx+266]
 cmp rax,[r12+16]
 ja .Lp2_callback_bad
 mov rdx,[r12+16]
 sub rdx,rax
 cmp rdx,SIG_BYTES
 jb .Lp2_callback_bad
 lea r8,[rbp+rax]
 mov r9d,SIG_BYTES
 mov rdi,rbx
 mov rsi,[r12+96]
 lea rdx,[rbp+48]
 mov ecx,MESSAGE_MAX
 call trnm_prepared_map_verify
 test rax,rax
 jnz .Lp2_callback_done
 inc qword ptr [r12+72]
 jmp .Lp2_callback_loop
.Lp2_callback_success:
 xor eax,eax
 jmp .Lp2_callback_done
.Lp2_callback_bad:
 mov eax,105
.Lp2_callback_done:
 LEAVE 248
.size trnm_prepared_callback_verify,.-trnm_prepared_callback_verify

/* Frozen rotation diagnostic ABI. Full validation precedes all output writes. */
.globl trnm_pq_prepared_map_snapshot_v1
.type trnm_pq_prepared_map_snapshot_v1,@function
trnm_pq_prepared_map_snapshot_v1:
 ENTER 88
 mov [r12],rdi
 mov [r12+32],rsi
 mov [r12+40],rdx
 call trnm_pq_rotation_kind@PLT
 cmp rax,1
 jne .Lp2_snapshot_input
 mov rax,[r12]
 mov rax,[rax+32]
 mov [r12+8],rax
 mov rax,[rax+32]
 mov [r12+16],rax
 mov rax,[rax+40]
 mov [r12+24],rax
 mov rdi,rax
 call .Lp2_valid_map
 test eax,eax
 jz .Lp2_snapshot_bad
 mov rbx,[r12+24]
 mov rax,[rbx+8]
 mov [r12+48],rax
 imul rax,rax,37024
 add rax,24
 mov [r12+56],rax
 cmp [r12+40],rax
 jb .Lp2_snapshot_short
 cmp qword ptr [r12+32],0
 je .Lp2_snapshot_input
 mov rdi,[r12+32]
 mov rsi,[r12+56]
 mov rdx,[r12]
 mov ecx,131136
 call .Lp2_disjoint
 test eax,eax
 jz .Lp2_snapshot_input
 mov rdi,[r12+32]
 mov rsi,[r12+56]
 mov rdx,[r12+8]
 mov ecx,164352
 call .Lp2_disjoint
 test eax,eax
 jz .Lp2_snapshot_input
 mov rdi,[r12+32]
 mov rsi,[r12+56]
 mov rdx,[r12+16]
 mov ecx,256
 call .Lp2_disjoint
 test eax,eax
 jz .Lp2_snapshot_input
 mov rdi,[r12+32]
 mov rsi,[r12+56]
 mov rdx,rbx
 mov ecx,MAP_BYTES
 call .Lp2_disjoint
 test eax,eax
 jz .Lp2_snapshot_input
 mov qword ptr [r12+64],0
.Lp2_snapshot_validate:
 mov rsi,[r12+64]
 cmp rsi,[r12+48]
 jae .Lp2_snapshot_header
 mov rdi,rbx
 call .Lp2_slot_cache
 test rax,rax
 jz .Lp2_snapshot_bad
 mov rdx,rax
 mov rdi,[r12+32]
 mov rsi,[r12+56]
 mov ecx,CACHE_TOTAL
 call .Lp2_disjoint
 test eax,eax
 jz .Lp2_snapshot_input
 inc qword ptr [r12+64]
 jmp .Lp2_snapshot_validate
.Lp2_snapshot_header:
 mov rbp,[r12+32]
 mov qword ptr [rbp],1
 mov rax,[rbx+MAP_GENERATION]
 mov [rbp+8],rax
 mov rax,[r12+48]
 mov [rbp+16],rax
 mov qword ptr [r12+64],0
.Lp2_snapshot_copy:
 mov rsi,[r12+64]
 cmp rsi,[r12+48]
 jae .Lp2_snapshot_success
 mov rdi,rbx
 call .Lp2_slot_cache
 mov [r12+72],rax
 imul rdx,qword ptr [r12+64],37024
 lea r13,[rbp+24+rdx]
 mov rdi,r13
 mov rsi,[r12+64]
 shl rsi,5
 lea rsi,[rbx+MAP_IDS+rsi]
 mov edx,32
 call memcpy@PLT
 lea rdi,[r13+32]
 mov rsi,[r12+72]
 add rsi,CACHE_PREPARED
 mov edx,CACHE_BYTES
 call memcpy@PLT
 inc qword ptr [r12+64]
 jmp .Lp2_snapshot_copy
.Lp2_snapshot_success:
 xor eax,eax
 jmp .Lp2_snapshot_done
.Lp2_snapshot_bad:
 mov eax,105
 jmp .Lp2_snapshot_done
.Lp2_snapshot_input:
 mov eax,104
 jmp .Lp2_snapshot_done
.Lp2_snapshot_short:
 mov eax,102
.Lp2_snapshot_done:
 LEAVE 88
.size trnm_pq_prepared_map_snapshot_v1,.-trnm_pq_prepared_map_snapshot_v1

/* Read-only diagnostic for normal shared initial-material retirement.
 * Returns the actual nonzero map refcount only after every cache owner binding
 * and prepared public header are re-read. It neither accepts a signature nor
 * publishes any caller-supplied result. Invalid diagnostics return zero. */
.globl trnm_pq_prepared_material_references_v2
.type trnm_pq_prepared_material_references_v2,@function
trnm_pq_prepared_material_references_v2:
 ENTER 24
 mov [r12],rdi
 call trnm_pq_release_kind@PLT
 cmp rax,2
 je .Lp2_refs_map
 cmp rax,3
 jne .Lp2_refs_bad
.Lp2_refs_map:
 mov rax,[r12]
 mov rbx,[rax+40]
 mov rdi,rbx
 call .Lp2_valid_map
 test eax,eax
 jz .Lp2_refs_bad
 xor ebp,ebp
.Lp2_refs_loop:
 cmp rbp,[rbx+8]
 jae .Lp2_refs_done
 mov rdi,rbx
 mov rsi,rbp
 call .Lp2_slot_cache
 test rax,rax
 jz .Lp2_refs_bad
 movabs rcx,0x4548434143353650
 cmp [rax+CACHE_PREPARED],rcx
 jne .Lp2_refs_bad
 cmp qword ptr [rax+CACHE_PREPARED+8],65
 jne .Lp2_refs_bad
 cmp qword ptr [rax+CACHE_PREPARED+48],CACHE_BYTES
 jne .Lp2_refs_bad
 cmp qword ptr [rax+CACHE_PREPARED+56],1
 jne .Lp2_refs_bad
 lea rdi,[rax+CACHE_PREPARED+16]
 mov rsi,rbp
 shl rsi,5
 lea rsi,[rbx+MAP_IDS+rsi]
 mov edx,32
 call memcmp@PLT
 test eax,eax
 jnz .Lp2_refs_bad
 inc rbp
 jmp .Lp2_refs_loop
.Lp2_refs_done:
 mov rax,[rbx]
 LEAVE 24
.Lp2_refs_bad:
 xor eax,eax
 LEAVE 24
.size trnm_pq_prepared_material_references_v2,.-trnm_pq_prepared_material_references_v2
.section .note.GNU-stack,"",@progbits
