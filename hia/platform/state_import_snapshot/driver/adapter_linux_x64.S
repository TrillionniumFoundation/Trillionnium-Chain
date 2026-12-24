/* Mechanical same-process snapshot carrier. Source-only draft.
 * SQL, row selection, hashing, metadata, publication and close commands are HIA.
 * This object never manufactures an SVP frame or interprets a row's status.
 * Target: x86_64 SysV GNU/Linux. One live owner is exclusively borrowed per call.
 * All entry points below and both HIA step entries are private linker symbols.
 */
.intel_syntax noprefix
.text
.set SQL_EXTENT, 1048576
.set MAX_PUBLIC_INPUT, 640
.set SQL_REQUEST, 256
.set ROW_COMMAND, 900256
.set ROW_COMMAND_LEN, 900048
.set PUBLISH_SOURCE, 900072
.set PUBLISH_OFFSET, 900080
.set PUBLISH_LENGTH, 900088
.set INITIAL_HEAP, 65536
.set INITIAL_OUTPUT, 4096
.set CONTEXT_BYTES, 128
.set OWNER_MAGIC, 0x314e574f50414e53

.set C_MAGIC, 0
.set C_PROVIDER, 8
.set C_STATE, 16
.set C_WORK, 24
.set C_RESPONSE, 32
.set C_HEAP, 40
.set C_HEAP_CAP, 48
.set C_OUTPUT, 56
.set C_OUTPUT_CAP, 64
.set C_INPUT, 72
.set C_INPUT_LEN, 80
.set C_DEAD, 88
.set C_ROW_INPUT, 96
.set C_ROW_INPUT_LEN, 104

.hidden trnm_snapshot_coordinator_step
.hidden trnm_snapshot_rows_step

/* On entry rsp == 8 (mod 16); six saves plus 72 local bytes align every call.
 * Locals: 0 initial-input pointer; 8 lock-held; 16 terminal length;
 * 24 terminal source pointer; 32 proposed mapping length;
 * 40 unpublished result allocation; 48 growth region (0 heap, 1 output).
 */
.macro SAVE
    push rbp
    push rbx
    push r12
    push r13
    push r14
    push r15
    sub rsp,72
.endm
.macro RESTORE
    add rsp,72
    pop r15
    pop r14
    pop r13
    pop r12
    pop rbx
    pop rbp
    ret
.endm

.globl trnm_snapshot_driver_new
.hidden trnm_snapshot_driver_new
.type trnm_snapshot_driver_new,@function
trnm_snapshot_driver_new:
    SAVE
    mov edi,1
    mov esi,CONTEXT_BYTES
    call calloc@PLT
    test rax,rax
    jz .Lnew_return
    mov r12,rax
    call trnm_task_provider_new@PLT
    test rax,rax
    jz .Lnew_fail
    mov [r12+C_PROVIDER],rax

    mov edi,1
    mov esi,SQL_EXTENT
    call calloc@PLT
    test rax,rax
    jz .Lnew_fail
    mov [r12+C_STATE],rax
    mov edi,1
    mov esi,SQL_EXTENT
    call calloc@PLT
    test rax,rax
    jz .Lnew_fail
    mov [r12+C_WORK],rax
    mov edi,1
    mov esi,SQL_EXTENT
    call calloc@PLT
    test rax,rax
    jz .Lnew_fail
    mov [r12+C_RESPONSE],rax

    mov esi,INITIAL_HEAP
    call .Lmap
    cmp rax,-1
    je .Lnew_fail
    mov [r12+C_HEAP],rax
    mov qword ptr [r12+C_HEAP_CAP],INITIAL_HEAP
    mov esi,INITIAL_OUTPUT
    call .Lmap
    cmp rax,-1
    je .Lnew_fail
    mov [r12+C_OUTPUT],rax
    mov qword ptr [r12+C_OUTPUT_CAP],INITIAL_OUTPUT

    movabs rax,OWNER_MAGIC
    mov [r12+C_MAGIC],rax
    mov rax,r12
    jmp .Lnew_return
.Lnew_fail:
    mov rdi,r12
    call .Ldestroy
    xor eax,eax
.Lnew_return:
    RESTORE
.size trnm_snapshot_driver_new,.-trnm_snapshot_driver_new

.globl trnm_snapshot_driver_invoke
.hidden trnm_snapshot_driver_invoke
.type trnm_snapshot_driver_invoke,@function
/* u64 invoke(owner, const input, input_len, unsigned char **out, u64 *out_len).
 * The caller owns every returned result until result_free; it survives owner
 * destruction. Null/zero output is installed before attempting any operation.
 */
trnm_snapshot_driver_invoke:
    SAVE
    mov r12,rdi
    mov r13,rcx
    mov r14,r8
    mov r15,rdx
    mov [rsp],rsi
    mov qword ptr [rsp+8],0
    mov qword ptr [rsp+40],0
    test r13,r13
    jz .Linvoke_invalid
    test r14,r14
    jz .Linvoke_invalid
    mov qword ptr [r13],0
    mov qword ptr [r14],0
    test r12,r12
    jz .Linvoke_invalid
    movabs rax,OWNER_MAGIC
    cmp [r12+C_MAGIC],rax
    jne .Linvoke_invalid
    cmp r15,MAX_PUBLIC_INPUT
    ja .Linvoke_invalid
    test r15,r15
    jz .Linvoke_lock
    cmp qword ptr [rsp],0
    je .Linvoke_invalid
.Linvoke_lock:
    mov rdi,[r12+C_PROVIDER]
    call trnm_task_provider_enter@PLT
    test eax,eax
    jnz .Linvoke_lock_failed
    mov qword ptr [rsp+8],1
    cmp qword ptr [r12+C_DEAD],0
    jne .Linvoke_dead
    cmp qword ptr [r12+C_INPUT],0
    jne .Linvoke_protocol
    cmp qword ptr [r12+C_ROW_INPUT],0
    jne .Linvoke_protocol

    /* Capture the caller's bytes once. The HIA continuation may yield often. */
    mov rdi,r15
    test rdi,rdi
    jnz .Lallocate_input
    mov edi,1
.Lallocate_input:
    call malloc@PLT
    test rax,rax
    jz .Linvoke_resource
    mov [r12+C_INPUT],rax
    mov [r12+C_INPUT_LEN],r15
    test r15,r15
    jz .Linput_ready
    mov rdi,rax
    mov rsi,[rsp]
    mov rdx,r15
    call memcpy@PLT
.Linput_ready:
    mov rdi,[r12+C_INPUT]
    mov rsi,[r12+C_INPUT_LEN]

.Lcoordinator:
    mov rdx,[r12+C_STATE]
    mov ecx,SQL_EXTENT
    mov r8,[r12+C_WORK]
    mov r9d,SQL_EXTENT
    call trnm_snapshot_coordinator_step
    /* The HIA ABI returns u32. Never use the undefined upper half of rax. */
    cmp eax,198
    je .Lprovider
    cmp eax,199
    je .Lrow_capture
    cmp eax,201
    je .Lprovider_reset
    test eax,eax
    jz .Lpublish
    cmp eax,100
    je .Linvoke_refused
    jmp .Linvoke_protocol

.Lprovider:
    mov rbx,[r12+C_STATE]
    mov rcx,[rbx+16]
    cmp rcx,SQL_EXTENT-SQL_REQUEST
    ja .Linvoke_protocol
    mov rdi,[r12+C_PROVIDER]
    mov rsi,[rbx+8]
    lea rdx,[rbx+SQL_REQUEST]
    mov r8,[r12+C_RESPONSE]
    mov r9d,SQL_EXTENT
    call trnm_task_provider@PLT
    /* These are mechanical sentinels, never SQLite or business statuses. */
    cmp rax,-1
    je .Linvoke_protocol
    cmp rax,-2
    je .Linvoke_resource
    cmp rax,SQL_EXTENT
    ja .Linvoke_resource
    cmp rax,24
    jb .Linvoke_protocol
    mov rdi,[r12+C_RESPONSE]
    mov rsi,rax
    jmp .Lcoordinator

.Lprovider_reset:
    mov rdi,[r12+C_RESPONSE]
    mov esi,SQL_EXTENT
    call .Lwipe
    mov rdi,[r12+C_PROVIDER]
    call trnm_task_provider_reset@PLT
    mov rdi,[r12+C_RESPONSE]
    mov [rdi],rax
    mov esi,8
    jmp .Lcoordinator

.Lrow_capture:
    cmp qword ptr [r12+C_ROW_INPUT],0
    jne .Linvoke_protocol
    mov rbx,[r12+C_STATE]
    mov r15,[rbx+ROW_COMMAND_LEN]
    cmp r15,64
    jb .Linvoke_protocol
    cmp r15,SQL_EXTENT-ROW_COMMAND
    ja .Linvoke_protocol
    mov rdi,r15
    call malloc@PLT
    test rax,rax
    jz .Linvoke_resource
    mov [r12+C_ROW_INPUT],rax
    mov [r12+C_ROW_INPUT_LEN],r15
    mov rdi,rax
    lea rsi,[rbx+ROW_COMMAND]
    mov rdx,r15
    call memcpy@PLT

.Lrow_retry:
    mov rdi,[r12+C_ROW_INPUT]
    mov rsi,[r12+C_ROW_INPUT_LEN]
    mov rdx,[r12+C_OUTPUT]
    mov rcx,[r12+C_OUTPUT_CAP]
    mov r8,[r12+C_HEAP]
    mov r9,[r12+C_HEAP_CAP]
    call trnm_snapshot_rows_step
    cmp eax,1
    je .Lrow_response
    cmp eax,4
    je .Lrow_closed
    cmp eax,2
    je .Lgrow_heap
    cmp eax,3
    je .Lgrow_output
    /* Includes documented row invariant-fatal 6. No fake domain response. */
    jmp .Linvoke_protocol

.Lgrow_heap:
    mov rdi,[r12+C_HEAP]
    mov rsi,[r12+C_HEAP_CAP]
    mov rdx,[rdi+80]
    mov qword ptr [rsp+48],0
    jmp .Lgrow_mapping
.Lgrow_output:
    mov rax,[r12+C_HEAP]
    mov rdx,[rax+88]
    mov rdi,[r12+C_OUTPUT]
    mov rsi,[r12+C_OUTPUT_CAP]
    mov qword ptr [rsp+48],1
.Lgrow_mapping:
    cmp rdx,rsi
    jbe .Linvoke_protocol
    test rdx,rdx
    js .Linvoke_resource
    mov rbx,rsi
.Lgrow_double:
    shl rbx,1
    jc .Linvoke_resource
    test rbx,rbx
    js .Linvoke_resource
    cmp rbx,rdx
    jb .Lgrow_double
    mov [rsp+32],rbx
    mov rdx,rbx
    mov ecx,1
    xor eax,eax
    call mremap@PLT
    cmp rax,-1
    je .Linvoke_resource
    mov rbx,[rsp+32]
    cmp qword ptr [rsp+48],0
    jne .Lsave_output_mapping
    mov [r12+C_HEAP],rax
    mov [r12+C_HEAP_CAP],rbx
    jmp .Lrow_retry
.Lsave_output_mapping:
    mov [r12+C_OUTPUT],rax
    mov [r12+C_OUTPUT_CAP],rbx
    jmp .Lrow_retry

.Lrow_response:
    mov rbx,[r12+C_HEAP]
    mov r15,[rbx+96]
    cmp r15,64
    jb .Linvoke_protocol
    cmp r15,[r12+C_OUTPUT_CAP]
    ja .Linvoke_protocol
    mov rax,[r12+C_OUTPUT]
    mov [rsp+24],rax
    jmp .Lrow_deliver
.Lrow_closed:
    /* rs_close zeroes its whole arena. Preserve the actual 64-byte reply in
     * disjoint fixed storage before erasing every byte of the row output.
     * This is close dispatch cleanup, without interpreting its business fields.
     */
    mov rdi,[r12+C_RESPONSE]
    mov esi,SQL_EXTENT
    call .Lwipe
    mov rdi,[r12+C_RESPONSE]
    mov rsi,[r12+C_OUTPUT]
    mov edx,64
    call memcpy@PLT
    mov rdi,[r12+C_OUTPUT]
    mov rsi,[r12+C_OUTPUT_CAP]
    call .Lwipe
    mov rax,[r12+C_RESPONSE]
    mov [rsp+24],rax
    mov r15d,64
.Lrow_deliver:
    /* Frame contents remain HIA's decision. Both 1 and 4 reach the same path. */
    mov rdi,[r12+C_ROW_INPUT]
    mov rsi,[r12+C_ROW_INPUT_LEN]
    call .Lwipe_free
    mov qword ptr [r12+C_ROW_INPUT],0
    mov qword ptr [r12+C_ROW_INPUT_LEN],0
    mov rdi,[rsp+24]
    mov rsi,r15
    jmp .Lcoordinator

.Lpublish:
    /* A private descriptor is constructed only by the native coordinator. */
    mov rbx,[r12+C_STATE]
    mov rax,[rbx+PUBLISH_SOURCE]
    test rax,rax
    jz .Lpublish_state
    cmp rax,1
    jne .Linvoke_protocol
    mov r15,[r12+C_OUTPUT]
    mov rcx,[r12+C_OUTPUT_CAP]
    jmp .Lpublish_span
.Lpublish_state:
    mov r15,rbx
    mov ecx,SQL_EXTENT
.Lpublish_span:
    mov rax,[rbx+PUBLISH_OFFSET]
    mov rdx,[rbx+PUBLISH_LENGTH]
    cmp rax,rcx
    ja .Linvoke_protocol
    sub rcx,rax
    cmp rdx,rcx
    ja .Linvoke_protocol
    add r15,rax
    mov [rsp+16],rdx
    mov [rsp+24],r15
    mov rdi,rdx
    add rdi,8
    jc .Linvoke_resource
    test rdi,rdi
    js .Linvoke_resource
    call malloc@PLT
    test rax,rax
    jz .Linvoke_resource
    mov [rsp+40],rax
    mov rdx,[rsp+16]
    mov [rax],rdx
    test rdx,rdx
    jz .Lpublish_captured
    lea rdi,[rax+8]
    mov rsi,[rsp+24]
    call memcpy@PLT
.Lpublish_captured:
    mov rdi,[r12+C_INPUT]
    mov rsi,[r12+C_INPUT_LEN]
    call .Lwipe_free
    mov qword ptr [r12+C_INPUT],0
    mov qword ptr [r12+C_INPUT_LEN],0
    /* Publish only after the real lock release succeeds; never retry a leave. */
    mov qword ptr [rsp+8],0
    mov rdi,[r12+C_PROVIDER]
    call trnm_task_provider_leave@PLT
    test eax,eax
    jnz .Linvoke_protocol
    mov rax,[rsp+40]
    add rax,8
    mov [r13],rax
    mov rax,[rsp+16]
    mov [r14],rax
    xor eax,eax
    jmp .Linvoke_return

.Linvoke_refused:
    mov r15d,100
    jmp .Linvoke_abort
.Linvoke_resource:
    mov r15d,103
    jmp .Linvoke_abort
.Linvoke_protocol:
    mov r15d,104
.Linvoke_abort:
    /* Failure has no published result and permanently poisons this owner. */
    mov rdi,[rsp+40]
    test rdi,rdi
    jz .Linvoke_abort_context
    add rdi,8
    call trnm_snapshot_driver_result_free
    mov qword ptr [rsp+40],0
.Linvoke_abort_context:
    mov rdi,r12
    call .Labort
    cmp qword ptr [rsp+8],0
    je .Linvoke_aborted
    mov qword ptr [rsp+8],0
    mov rdi,[r12+C_PROVIDER]
    call trnm_task_provider_leave@PLT
    test eax,eax
    jz .Linvoke_aborted
    mov r15d,104
.Linvoke_aborted:
    mov eax,r15d
    jmp .Linvoke_return

.Linvoke_dead:
    mov qword ptr [rsp+8],0
    mov rdi,[r12+C_PROVIDER]
    call trnm_task_provider_leave@PLT
    mov eax,104
    jmp .Linvoke_return
.Linvoke_lock_failed:
    /* Caller owns an exclusive live context even if its pthread lock failed. */
    mov rdi,r12
    call .Labort
.Linvoke_invalid:
    mov eax,104
.Linvoke_return:
    RESTORE
.size trnm_snapshot_driver_invoke,.-trnm_snapshot_driver_invoke

.globl trnm_snapshot_driver_result_free
.hidden trnm_snapshot_driver_result_free
.type trnm_snapshot_driver_result_free,@function
trnm_snapshot_driver_result_free:
    test rdi,rdi
    jz .Lresult_free_return
    sub rsp,8
    mov rsi,[rdi-8]
    add rsi,8
    sub rdi,8
    call .Lwipe_free
    add rsp,8
.Lresult_free_return:
    ret
.size trnm_snapshot_driver_result_free,.-trnm_snapshot_driver_result_free

.globl trnm_snapshot_driver_free
.hidden trnm_snapshot_driver_free
.type trnm_snapshot_driver_free,@function
/* Best-effort destructor, not a successful-close certificate. For an observable
 * close, invoke the HIA empty-input close explicitly and inspect its response.
 */
trnm_snapshot_driver_free:
    test rdi,rdi
    jz .Lfree_null
    SAVE
    mov r12,rdi
    movabs rax,OWNER_MAGIC
    cmp [r12+C_MAGIC],rax
    jne .Lfree_return
    cmp qword ptr [r12+C_DEAD],0
    jne .Lfree_destroy
    xor esi,esi
    xor edx,edx
    lea rcx,[rsp]
    lea r8,[rsp+8]
    call trnm_snapshot_driver_invoke
    mov rdi,[rsp]
    call trnm_snapshot_driver_result_free
.Lfree_destroy:
    mov rdi,r12
    call .Ldestroy
.Lfree_return:
    RESTORE
.Lfree_null:
    ret
.size trnm_snapshot_driver_free,.-trnm_snapshot_driver_free

/* Only mechanical Linux allocation functions follow. No SQLite/row frame
 * interpretation, ad-hoc SQL, public-handle minting or accepted flags.
 */
.Lmap:
    sub rsp,8
    xor edi,edi
    mov edx,3
    mov ecx,34
    mov r8d,-1
    xor r9d,r9d
    call mmap@PLT
    add rsp,8
    ret

.Lwipe:
    test rdi,rdi
    jz .Lwipe_return
    mov rcx,rsi
    xor eax,eax
    cld
    rep stosb
.Lwipe_return:
    ret

.Lwipe_free:
    test rdi,rdi
    jz .Lwipe_free_return
    sub rsp,8
    mov [rsp],rdi
    call .Lwipe
    mov rdi,[rsp]
    call free@PLT
    add rsp,8
.Lwipe_free_return:
    ret

.Lwipe_unmap:
    test rdi,rdi
    jz .Lwipe_unmap_return
    sub rsp,24
    mov [rsp],rdi
    mov [rsp+8],rsi
    call .Lwipe
    mov rdi,[rsp]
    mov rsi,[rsp+8]
    call munmap@PLT
    add rsp,24
.Lwipe_unmap_return:
    ret

.Labort:
    SAVE
    mov r12,rdi
    mov qword ptr [r12+C_DEAD],1
    mov rdi,[r12+C_PROVIDER]
    call trnm_task_provider_reset@PLT
    mov rdi,[r12+C_STATE]
    mov esi,SQL_EXTENT
    call .Lwipe
    mov rdi,[r12+C_WORK]
    mov esi,SQL_EXTENT
    call .Lwipe
    mov rdi,[r12+C_RESPONSE]
    mov esi,SQL_EXTENT
    call .Lwipe
    mov rdi,[r12+C_HEAP]
    mov rsi,[r12+C_HEAP_CAP]
    call .Lwipe
    mov rdi,[r12+C_OUTPUT]
    mov rsi,[r12+C_OUTPUT_CAP]
    call .Lwipe
    mov rdi,[r12+C_INPUT]
    mov rsi,[r12+C_INPUT_LEN]
    call .Lwipe_free
    mov qword ptr [r12+C_INPUT],0
    mov qword ptr [r12+C_INPUT_LEN],0
    mov rdi,[r12+C_ROW_INPUT]
    mov rsi,[r12+C_ROW_INPUT_LEN]
    call .Lwipe_free
    mov qword ptr [r12+C_ROW_INPUT],0
    mov qword ptr [r12+C_ROW_INPUT_LEN],0
    RESTORE

.Ldestroy:
    SAVE
    mov r12,rdi
    mov rdi,[r12+C_PROVIDER]
    call trnm_task_provider_free@PLT
    mov rdi,[r12+C_STATE]
    mov esi,SQL_EXTENT
    call .Lwipe_free
    mov rdi,[r12+C_WORK]
    mov esi,SQL_EXTENT
    call .Lwipe_free
    mov rdi,[r12+C_RESPONSE]
    mov esi,SQL_EXTENT
    call .Lwipe_free
    mov rdi,[r12+C_HEAP]
    mov rsi,[r12+C_HEAP_CAP]
    call .Lwipe_unmap
    mov rdi,[r12+C_OUTPUT]
    mov rsi,[r12+C_OUTPUT_CAP]
    call .Lwipe_unmap
    mov rdi,[r12+C_INPUT]
    mov rsi,[r12+C_INPUT_LEN]
    call .Lwipe_free
    mov rdi,[r12+C_ROW_INPUT]
    mov rsi,[r12+C_ROW_INPUT_LEN]
    call .Lwipe_free
    mov rdi,r12
    mov esi,CONTEXT_BYTES
    call .Lwipe_free
    RESTORE

.section .note.GNU-stack,"",@progbits

