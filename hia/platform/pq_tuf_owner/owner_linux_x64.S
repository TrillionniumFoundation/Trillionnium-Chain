/* Authoring reference only. The delivered object is emitted by native HIA.
 * All business canonicalization/ML-DSA is the reviewed native HIA body.
 * C ABI: immutable live handles, independent invocation storage, explicit drops. */
.intel_syntax noprefix
.text
.set MAGIC, 0x313030304f465554
.set HEADER, 80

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

/* Ordinary native allocator ownership; no application callback or global state. */
.type object_new,@function
object_new:
    push rbx
    push rbp
    sub rsp,8
    mov rbx,rdi
    mov rbp,rsi
    add rsi,HEADER
    jc object_new_failure
    js object_new_failure
    mov rdi,rsi
    call malloc@PLT
    test rax,rax
    jz object_new_done
    mov r8,rax
    mov rdi,rax
    xor eax,eax
    mov ecx,10
    cld
    rep stosq
    movabs rax,MAGIC
    mov [r8],rax
    mov [r8+8],rbx
    lea rax,[rbp+HEADER]
    mov [r8+16],rax
    mov rax,r8
    jmp object_new_done
object_new_failure:
    xor eax,eax
object_new_done:
    add rsp,8
    pop rbp
    pop rbx
    ret

.type wipe_free,@function
wipe_free:
    test rdi,rdi
    jz wipe_free_empty
    push rbx
    mov rbx,rdi
    mov rcx,rsi
    xor eax,eax
    cld
    rep stosb
    mov rdi,rbx
    call free@PLT
    pop rbx
wipe_free_empty:
    xor eax,eax
    ret

.type is_value,@function
is_value:
    test rdi,rdi
    jz no_value
    movabs rax,MAGIC
    cmp [rdi],rax
    jne no_value
    cmp qword ptr [rdi+8],1
    jne no_value
    mov eax,1
    ret
no_value:
    xor eax,eax
    ret

.type clone_value,@function
clone_value:
    push rbx
    mov rbx,rdi
    mov rsi,[rbx+24]
    mov edi,1
    call object_new
    test rax,rax
    jz clone_done
    mov rdx,[rbx+24]
    mov [rax+24],rdx
    lea rdi,[rax+HEADER]
    lea rsi,[rbx+HEADER]
    call memcpy@PLT
    sub rax,HEADER
clone_done:
    pop rbx
    ret

PUBLIC trnm_tuf_kind
    test rdi,rdi
    jz zero_scalar
    movabs rax,MAGIC
    cmp [rdi],rax
    jne zero_scalar
    mov rax,[rdi+8]
    ret
zero_scalar:
    xor eax,eax
    ret

PUBLIC trnm_tuf_value_jvt1
    mov r10d,1
    jmp payload_view
PUBLIC trnm_tuf_error_text_bytes
    mov r10d,5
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

PUBLIC trnm_tuf_signature_bytes
    test rdi,rdi
    jz empty_view
    movabs rax,MAGIC
    cmp [rdi],rax
    jne empty_view
    cmp qword ptr [rdi+8],2
    jne empty_view
    mov rdi,[rdi+32]
    jmp trnm_pq_signature_bytes@PLT

PUBLIC trnm_tuf_observation_signed_value
    test rdi,rdi
    jz zero_scalar
    movabs rax,MAGIC
    cmp [rdi],rax
    jne zero_scalar
    mov rax,[rdi+8]
    cmp rax,3
    je observation_value
    cmp rax,4
    jne zero_scalar
observation_value:
    mov rax,[rdi+32]
    ret

PUBLIC trnm_tuf_observation_signer_key_id
    test rdi,rdi
    jz empty_view
    movabs rax,MAGIC
    cmp [rdi],rax
    jne empty_view
    mov rax,[rdi+8]
    cmp rax,3
    je observation_key
    cmp rax,4
    jne empty_view
observation_key:
    lea rax,[rdi+48]
    mov edx,32
    ret

PUBLIC trnm_tuf_error_code
    test rdi,rdi
    jz invalid_scalar
    movabs rax,MAGIC
    cmp [rdi],rax
    jne invalid_scalar
    cmp qword ptr [rdi+8],255
    jne invalid_scalar
    mov rax,[rdi+40]
    ret
invalid_scalar:
    mov rax,-1
    ret

.macro CRYPTO_GET name,target
PUBLIC \name
    test rdi,rdi
    jz invalid_scalar
    movabs rax,MAGIC
    cmp [rdi],rax
    jne invalid_scalar
    cmp qword ptr [rdi+8],255
    jne invalid_scalar
    cmp qword ptr [rdi+40],5
    jne invalid_scalar
    mov rdi,[rdi+32]
    jmp \target@PLT
.endm
CRYPTO_GET trnm_tuf_crypto_error_code,trnm_pq_value_code
CRYPTO_GET trnm_tuf_crypto_error_detail_a,trnm_pq_value_detail_a
CRYPTO_GET trnm_tuf_crypto_error_detail_b,trnm_pq_value_detail_b

PUBLIC trnm_tuf_drop
    test rdi,rdi
    jz zero_scalar
    movabs rax,MAGIC
    cmp [rdi],rax
    jne drop_argument
    push rbx
    mov rbx,rdi
    mov rax,[rbx+8]
    cmp rax,1
    je drop_storage
    cmp rax,2
    je drop_pq
    cmp rax,3
    je drop_storage
    cmp rax,4
    je drop_value
    cmp rax,5
    je drop_storage
    cmp rax,255
    jne drop_bad_kind
    cmp qword ptr [rbx+40],5
    je drop_pq
    jmp drop_storage
drop_pq:
    mov rdi,[rbx+32]
    call trnm_pq_drop@PLT
    test rax,rax
    jnz drop_internal
    jmp drop_storage
drop_value:
    mov rdi,[rbx+32]
    call trnm_tuf_drop
    test rax,rax
    jnz drop_internal
drop_storage:
    mov rdi,rbx
    mov rsi,[rbx+16]
    call wipe_free
    pop rbx
    xor eax,eax
    ret
drop_bad_kind:
    pop rbx
drop_argument:
    mov eax,104
    ret
drop_internal:
    pop rbx
    mov eax,105
    ret

/* constructor slots: input, size, copy, work, work-size, object, status. */
PUBLIC trnm_tuf_value_from_jvt1
    ENTER 104
    mov [r12],rdi
    mov [r12+8],rsi
    lea rdi,[r12+16]
    xor eax,eax
    mov ecx,11
    cld
    rep stosq
    cmp qword ptr [r12],0
    je value_argument
    mov rax,[r12+8]
    cmp rax,9
    jb value_argument
    cmp rax,-89
    ja value_allocation
    sub rax,4
    xor edx,edx
    mov ecx,5
    div rcx
    add rax,2
    jc value_allocation
    mov ecx,104
    mul rcx
    test rdx,rdx
    jnz value_allocation
    add rax,256
    jc value_allocation
    js value_allocation
    mov [r12+32],rax
    mov rdi,[r12+8]
    call malloc@PLT
    test rax,rax
    jz value_allocation
    mov [r12+16],rax
    mov rdi,rax
    mov rsi,[r12]
    mov rdx,[r12+8]
    call memcpy@PLT
    mov rdi,[r12+32]
    call malloc@PLT
    test rax,rax
    jz value_allocation
    mov [r12+24],rax
    mov edi,1
    mov rsi,[r12+8]
    call object_new
    test rax,rax
    jz value_allocation
    mov [r12+40],rax
    mov rdi,[r12+16]
    mov rsi,[r12+8]
    lea rdx,[rax+72]
    lea rcx,[rsi+8]
    mov r8,[r12+24]
    mov r9,[r12+32]
    call trnm_tuf_value_private
    test eax,eax
    jz value_admitted
    cmp eax,100
    je value_argument
    jmp value_internal
value_admitted:
    mov rbx,[r12+40]
    mov rax,[rbx+72]
    cmp rax,9
    jb value_internal
    cmp rax,[r12+8]
    ja value_internal
    mov [rbx+24],rax
    mov qword ptr [rbx+72],0
    jmp value_cleanup
value_argument:
    mov qword ptr [r12+48],104
    jmp value_cleanup
value_allocation:
    mov qword ptr [r12+48],103
    jmp value_cleanup
value_internal:
    mov qword ptr [r12+48],105
value_cleanup:
    mov rdi,[r12+16]
    mov rsi,[r12+8]
    call wipe_free
    mov rdi,[r12+24]
    mov rsi,[r12+32]
    call wipe_free
    cmp qword ptr [r12+48],0
    je value_return
    mov rdi,[r12+40]
    call trnm_tuf_drop
    mov qword ptr [r12+40],0
value_return:
    mov rax,[r12+48]
    mov rdx,[r12+40]
    LEAVE 104

/* Operation modes: sign=1, borrowed verify=2, independent-owned verify=3.
 * Each call owns its request/work and temporary PQ results, never the caller's
 * PQ key/verifier or original Value. Only a successful actual PQ verification
 * reaches the private observation allocation. */
PUBLIC trnm_tuf_sign_v1
    mov eax,1
    jmp operation
PUBLIC trnm_tuf_verify_borrowed_v1
    mov eax,2
    jmp operation
PUBLIC trnm_tuf_verify_owned_v1
    mov eax,3
operation:
    ENTER 248
    mov [r12],rdi
    mov [r12+8],rsi
    mov [r12+16],rdx
    mov [r12+24],rcx
    mov [r12+32],r8
    mov [r12+40],r9
    mov [r12+48],rax
    lea rdi,[r12+56]
    xor eax,eax
    mov ecx,24
    cld
    rep stosq
    mov rdi,[r12]
    call trnm_pq_kind@PLT
    mov ecx,3
    cmp qword ptr [r12+48],1
    jne operation_key_kind
    mov ecx,2
operation_key_kind:
    cmp rax,rcx
    jne operation_argument
    mov rdi,[r12+24]
    call is_value
    test eax,eax
    jz operation_argument
    cmp qword ptr [r12+16],0
    je operation_scheme_pointer
    cmp qword ptr [r12+8],0
    je operation_argument
operation_scheme_pointer:
    cmp qword ptr [r12+48],1
    je operation_signature_pointer
    cmp qword ptr [r12+40],0
    je operation_signature_pointer
    cmp qword ptr [r12+32],0
    je operation_argument
operation_signature_pointer:
    mov rax,[r12+24]
    mov [r12+88],rax
    cmp qword ptr [r12+48],3
    jne operation_value_ready
    mov rdi,rax
    mov qword ptr [r12+88],0
    call clone_value
    test rax,rax
    jz operation_allocation
    mov [r12+88],rax
operation_value_ready:
    mov rax,[rax+24]
    add rax,[r12+16]
    jc operation_allocation
    add rax,8
    jc operation_allocation
    js operation_allocation
    mov [r12+64],rax
    mov rdi,rax
    call malloc@PLT
    test rax,rax
    jz operation_allocation
    mov [r12+56],rax
    mov rdx,[r12+16]
    mov [rax],rdx
    test rdx,rdx
    jz operation_copy_value
    lea rdi,[rax+8]
    mov rsi,[r12+8]
    call memcpy@PLT
operation_copy_value:
    mov rdi,[r12+56]
    add rdi,[r12+16]
    add rdi,8
    mov rax,[r12+88]
    lea rsi,[rax+HEADER]
    mov rdx,[rax+24]
    call memcpy@PLT
    mov rax,[r12+88]
    mov rax,[rax+24]
    sub rax,4
    xor edx,edx
    mov ecx,5
    div rcx
    add rax,2
    jc operation_allocation
    mov ecx,104
    mul rcx
    test rdx,rdx
    jnz operation_allocation
    add rax,135424
    jc operation_allocation
    js operation_allocation
    mov [r12+80],rax
    mov rdi,rax
    call malloc@PLT
    test rax,rax
    jz operation_allocation
    mov [r12+72],rax
    mov rdi,[r12+56]
    mov rsi,[r12+64]
    lea rdx,[r12+128]
    mov ecx,68
    mov r8,[r12+72]
    mov r9,[r12+80]
    call trnm_tuf_presign_private
    test eax,eax
    jz operation_crypto
    cmp eax,1
    jb operation_internal
    cmp eax,4
    jbe operation_tuf_error
    cmp eax,100
    je operation_argument
    jmp operation_internal
operation_tuf_error:
    mov eax,eax
    mov [r12+120],rax
    mov edi,255
    xor esi,esi
    call object_new
    test rax,rax
    jz operation_allocation
    mov [r12+96],rax
    mov rdx,[r12+120]
    mov [rax+40],rdx
    jmp operation_cleanup
operation_crypto:
    mov rdi,[r12]
    lea rsi,[r12+128]
    mov edx,68
    cmp qword ptr [r12+48],1
    jne operation_verify
    call trnm_pq_sign_exact_message@PLT
    jmp operation_crypto_returned
operation_verify:
    mov rcx,[r12+32]
    mov r8,[r12+40]
    call trnm_pq_verify_exact_message@PLT
operation_crypto_returned:
    mov [r12+104],rdx
    test rax,rax
    jnz operation_pq_abi_failure
    test rdx,rdx
    jz operation_internal
    mov rdi,rdx
    call trnm_pq_kind@PLT
    cmp rax,255
    je operation_crypto_error
    cmp qword ptr [r12+48],1
    jne operation_verified
    cmp rax,101
    jne operation_internal
    mov edi,2
    xor esi,esi
    call object_new
    test rax,rax
    jz operation_allocation
    mov [r12+96],rax
    mov rdx,[r12+104]
    mov [rax+32],rdx
    mov qword ptr [r12+104],0
    jmp operation_cleanup
operation_crypto_error:
    mov edi,255
    xor esi,esi
    call object_new
    test rax,rax
    jz operation_allocation
    mov [r12+96],rax
    mov qword ptr [rax+40],5
    mov rdx,[r12+104]
    mov [rax+32],rdx
    mov qword ptr [r12+104],0
    jmp operation_cleanup
operation_verified:
    cmp rax,102
    jne operation_internal
    mov rdi,[r12+104]
    call trnm_pq_message_signer_key_id@PLT
    cmp rdx,32
    jne operation_internal
    test rax,rax
    jz operation_internal
    mov [r12+216],rax
    mov edi,3
    cmp qword ptr [r12+48],3
    jne operation_observation_allocate
    mov edi,4
operation_observation_allocate:
    xor esi,esi
    call object_new
    test rax,rax
    jz operation_allocation
    mov [r12+96],rax
    mov rdx,[r12+88]
    mov [rax+32],rdx
    mov qword ptr [r12+88],0
    lea rdi,[rax+48]
    mov rsi,[r12+216]
    mov edx,32
    call memcpy@PLT
    jmp operation_cleanup
operation_pq_abi_failure:
    mov [r12+112],rax
    jmp operation_cleanup
operation_argument:
    mov qword ptr [r12+112],104
    jmp operation_cleanup
operation_allocation:
    mov qword ptr [r12+112],103
    jmp operation_cleanup
operation_internal:
    mov qword ptr [r12+112],105
operation_cleanup:
    mov rdi,[r12+104]
    test rdi,rdi
    jz operation_release_value
    call trnm_pq_drop@PLT
    test rax,rax
    jz operation_release_value
    mov qword ptr [r12+112],105
operation_release_value:
    cmp qword ptr [r12+48],3
    jne operation_release_buffers
    mov rdi,[r12+88]
    call trnm_tuf_drop
    test rax,rax
    jz operation_release_buffers
    mov qword ptr [r12+112],105
operation_release_buffers:
    mov rdi,[r12+72]
    mov rsi,[r12+80]
    call wipe_free
    mov rdi,[r12+56]
    mov rsi,[r12+64]
    call wipe_free
    cmp qword ptr [r12+112],0
    je operation_return
    mov rdi,[r12+96]
    call trnm_tuf_drop
    mov qword ptr [r12+96],0
operation_return:
    lea rdi,[r12+128]
    mov ecx,68
    xor eax,eax
    cld
    rep stosb
    mov rax,[r12+112]
    mov rdx,[r12+96]
    LEAVE 248

/* Error formatting borrows the error. Crypto's owned native error is formatted
 * through the unchanged PQ public formatter and released after its bytes copy. */
PUBLIC trnm_tuf_error_display
    ENTER 104
    mov [r12],rdi
    lea rdi,[r12+8]
    xor eax,eax
    mov ecx,12
    cld
    rep stosq
    mov rdi,[r12]
    call trnm_tuf_error_code
    cmp rax,1
    je display_scheme
    cmp rax,2
    je display_object
    cmp rax,3
    je display_integer
    cmp rax,4
    je display_limit
    cmp rax,5
    jne display_argument
    mov rdi,[r12]
    mov rdi,[rdi+32]
    call trnm_pq_error_display@PLT
    mov [r12+8],rdx
    test rax,rax
    jnz display_pq_failure
    test rdx,rdx
    jz display_internal
    mov rdi,rdx
    call trnm_pq_kind@PLT
    cmp rax,115
    jne display_internal
    mov rdi,[r12+8]
    call trnm_pq_value_bytes@PLT
    mov [r12+16],rax
    mov [r12+24],rdx
    lea rax,[rip+crypto_text]
    mov [r12+32],rax
    mov qword ptr [r12+40],crypto_end-crypto_text
    jmp display_allocate
display_scheme:
    lea rax,[rip+scheme_text]
    mov edx,scheme_end-scheme_text
    jmp display_direct
display_object:
    lea rax,[rip+object_text]
    mov edx,object_end-object_text
    jmp display_direct
display_integer:
    lea rax,[rip+integer_text]
    mov edx,integer_end-integer_text
    jmp display_direct
display_limit:
    lea rax,[rip+limit_text]
    mov edx,limit_end-limit_text
display_direct:
    mov [r12+32],rax
    mov [r12+40],rdx
display_allocate:
    mov rsi,[r12+24]
    add rsi,[r12+40]
    jc display_allocation
    js display_allocation
    mov [r12+56],rsi
    mov edi,5
    call object_new
    test rax,rax
    jz display_allocation
    mov [r12+48],rax
    mov rdx,[r12+56]
    mov [rax+24],rdx
    lea rdi,[rax+HEADER]
    mov rsi,[r12+32]
    mov rdx,[r12+40]
    call memcpy@PLT
    cmp qword ptr [r12+24],0
    je display_cleanup
    mov rdi,[r12+48]
    add rdi,HEADER
    add rdi,[r12+40]
    mov rsi,[r12+16]
    mov rdx,[r12+24]
    call memcpy@PLT
    jmp display_cleanup
display_pq_failure:
    mov [r12+64],rax
    jmp display_cleanup
display_argument:
    mov qword ptr [r12+64],104
    jmp display_cleanup
display_allocation:
    mov qword ptr [r12+64],103
    jmp display_cleanup
display_internal:
    mov qword ptr [r12+64],105
display_cleanup:
    mov rdi,[r12+8]
    test rdi,rdi
    jz display_release_output
    call trnm_pq_drop@PLT
    test rax,rax
    jz display_release_output
    mov qword ptr [r12+64],105
display_release_output:
    cmp qword ptr [r12+64],0
    je display_return
    mov rdi,[r12+48]
    call trnm_tuf_drop
    mov qword ptr [r12+48],0
display_return:
    mov rax,[r12+64]
    mov rdx,[r12+48]
    LEAVE 104

.section .rodata
scheme_text: .ascii "trusted TUF scheme must be exactly ml-dsa-65/1"
scheme_end:
object_text: .ascii "TUF signed metadata must be an object"
object_end:
integer_text: .ascii "TUF canonical JSON permits only i64/u64 integers here"
integer_end:
limit_text: .ascii "TUF canonical metadata resource limit exceeded"
limit_end:
crypto_text: .ascii "TUF ML-DSA-65 verification/signing: "
crypto_end:
.section .note.GNU-stack,"",@progbits
