/* Complete replace<MessageIngressRecord> composition. HIA owns all typed
 * JSON encoding and SHA-256 comparison. Ordinary ABI and OS owner calls
 * preserve encode -> snapshot lock -> read -> compare -> atomic write. */
.intel_syntax noprefix
.text
.include "owner_offsets.inc"
.set WJR_STDIO,0x100000000
.set WJR_SEMANTIC,0x300000000
.set WJR_ABI,0x400000000
.set WJR_ALLOCATION,0x500000000
.set WJR_INTERNAL,0x800000000
.set WJR_MAGIC,0x00324c50524a5754
.macro WJR_SAVE amount
 push rbx
 push rbp
 push r12
 push r13
 push r14
 push r15
 sub rsp,\amount
.endm
.macro WJR_RESTORE amount
 add rsp,\amount
 pop r15
 pop r14
 pop r13
 pop r12
 pop rbp
 pop rbx
 ret
.endm

/* Expected is32 live bytes, result is80 live bytes. Caller spans disjoint. */
.globl trnm_worker_journal_replace_v2
.type trnm_worker_journal_replace_v2,@function
trnm_worker_journal_replace_v2:
 /* Seventh argument owns the unique failure token. Initialize before all
  * valid-call effects. Invalid ABI calls do not promise output writes. */
 mov r10,[rsp+8]
 test r10,r10
 jz wjr_bad_abi
 test r8,r8
 jz wjr_bad_abi
 test r9,r9
 jz wjr_bad_abi
 test rsi,rsi
 js wjr_bad_abi
 test rcx,rcx
 js wjr_bad_abi
 test rdi,rdi
 jnz wjr_path_ok
 test rsi,rsi
 jnz wjr_bad_abi
wjr_path_ok:
 test rdx,rdx
 jnz wjr_wire_ok
 test rcx,rcx
 jnz wjr_bad_abi
wjr_wire_ok:
 WJR_SAVE 1544
 mov r10,[rsp+1600]
 mov [rsp+120],r10
 mov qword ptr [r10],0
 mov [rsp],rdi
 mov [rsp+8],rsi
 mov [rsp+16],rdx
 mov [rsp+24],rcx
 mov [rsp+32],r8
 mov [rsp+40],r9
 mov qword ptr [rsp+48],0
 mov qword ptr [rsp+56],0
 mov qword ptr [rsp+64],0
 mov qword ptr [rsp+72],0
 mov rdi,r9
 xor eax,eax
 mov ecx,10
 cld
 rep stosq
 movabs rax,WJR_MAGIC
 mov [r9],rax
 mov qword ptr [r9+40],1
 /* Entire measurement/refusal precedes allocation and filesystem effects. */
 mov rdi,[rsp+16]
 mov rsi,[rsp+24]
 lea rdx,[rsp+256]
 xor ecx,ecx
 lea r8,[rsp+128]
 mov r9d,128
 call wjr_encode
 test rax,rax
 jz wjr_encoded
 mov edx,0xfffffffe
 cmp rax,rdx
 jne wjr_encode_error
 mov rsi,[rsp+136]
 test rsi,rsi
 jz wjr_internal_error
 cmp rsi,67108864
 ja wjr_internal_error
 mov [rsp+72],rsi
 xor edi,edi
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 cmp rax,-4095
 jae wjr_allocation_errno
 mov [rsp+64],rax
 mov rdi,[rsp+16]
 mov rsi,[rsp+24]
 mov rdx,rax
 mov rcx,[rsp+72]
 lea r8,[rsp+128]
 mov r9d,128
 call wjr_encode
 cmp rax,[rsp+72]
 jne wjr_internal_error
wjr_encoded:
 mov rdi,[rsp+40]
 mov rax,[rsp+72]
 mov [rdi+8],rax
 mov qword ptr [rdi+40],2
 mov rdi,[rsp]
 mov rsi,[rsp+8]
 lea rdx,[rsp+48]
 call wjr_snapshot_lock
 test rax,rax
 jnz wjr_finish
 mov rdi,[rsp+40]
 mov qword ptr [rdi+40],3
 mov rdi,[rsp]
 mov rsi,[rsp+8]
 lea rdx,[rsp+56]
 lea rcx,[rsp+104]
 call wjr_read_raw
 test rax,rax
 jz wjr_view
 movabs rdx,0x600000000
 cmp rax,rdx
 jne wjr_finish
 mov rdi,[rsp+40]
 mov rdx,[rsp+56]
 mov rdx,[rdx+24]
 mov [rdi+16],rdx
 mov rdx,[rsp+104]
 mov [rdi+24],rdx
 mov rdx,[rsp+112]
 mov [rdi+32],rdx
 jmp wjr_finish
wjr_view:
 mov rdi,[rsp+56]
 lea rsi,[rsp+80]
 lea rdx,[rsp+88]
 call wjr_read_view
 test rax,rax
 jnz wjr_finish
 mov rdi,[rsp+40]
 mov rax,[rsp+88]
 mov [rdi+16],rax
 mov qword ptr [rdi+40],4
 mov rsi,[rsp+32]
 lea rdi,[rsp+256]
 mov ecx,4
 cld
 rep movsq
 mov rdi,[rsp+80]
 mov rsi,[rsp+88]
 lea rdx,[rsp+256]
 mov ecx,64
 lea r8,[rsp+320]
 mov r9d,1208
 call wjr_digest
 mov r12,rax
 mov rdi,[rsp+40]
 add rdi,48
 lea rsi,[rsp+288]
 mov ecx,4
 cld
 rep movsq
 cmp r12,1
 je wjr_stale
 test r12,r12
 jnz wjr_internal_error
 mov rdi,[rsp+40]
 mov qword ptr [rdi+40],5
 mov rdi,[rsp]
 mov rsi,[rsp+8]
 mov rdx,[rsp+64]
 mov rcx,[rsp+72]
 call trnm_worker_journal_atomic_write_v1
 test rax,rax
 jnz wjr_finish
 mov rdi,[rsp+40]
 mov qword ptr [rdi+40],6
 jmp wjr_finish
wjr_stale:
 movabs rax,WJR_SEMANTIC+15
 jmp wjr_finish
wjr_encode_error:
 mov edx,0xfffffffd
 cmp rax,rdx
 je wjr_record_capacity
 mov edx,0xfffffffc
 cmp rax,rdx
 je wjr_byte_capacity
 mov edx,0xffffffff
 cmp rax,rdx
 jne wjr_internal_error
 movabs rax,WJR_ABI+1
 jmp wjr_finish
wjr_record_capacity:
 movabs rax,WJR_SEMANTIC+10
 jmp wjr_finish
wjr_byte_capacity:
 movabs rax,WJR_SEMANTIC+8
 jmp wjr_finish
wjr_allocation_errno:
 neg rax
 movabs rdx,WJR_ALLOCATION
 or rax,rdx
 jmp wjr_finish
wjr_internal_error:
 movabs rax,WJR_INTERNAL+65539
wjr_finish:
 mov [rsp+96],rax
 /* Original drops preserve the primary Result. */
 mov rdi,[rsp+56]
 test rdi,rdi
 jz wjr_drop_lock
 /* The v3 raw reader already closed its File. Transfer its immutable
  * same-read allocation only for the exact UTF-8 status. */
 movabs rdx,0x600000000
 cmp qword ptr [rsp+96],rdx
 je wjr_drop_lock
 call wjr_read_release
wjr_drop_lock:
 mov rdi,[rsp+48]
 test rdi,rdi
 jz wjr_drop_encoded
 call wjr_snapshot_release
wjr_drop_encoded:
 mov rdi,[rsp+64]
 test rdi,rdi
 jz wjr_return
 mov rsi,[rsp+72]
 mov eax,11
 syscall
wjr_return:
 mov rax,[rsp+96]
 movabs rdx,0x600000000
 cmp rax,rdx
 jne wjr_return_status
 mov rdx,[rsp+120]
 mov rcx,[rsp+56]
 mov [rdx],rcx
wjr_return_status:
 WJR_RESTORE 1544
.size trnm_worker_journal_replace_v2,.-trnm_worker_journal_replace_v2
wjr_bad_abi:
 movabs rax,WJR_ABI
 ret

/* Live immutable failed reader token; no failed-path reopening. */
.macro WJR_UTF8_OWNER
 test rdi,rdi
 jz wjr_utf8_bad_owner
 movabs rax,0x3330305741524a57
 cmp [rdi],rax
 jne wjr_utf8_bad_owner
 movabs rax,0x600000000
 cmp [rdi+104],rax
 jne wjr_utf8_bad_owner
.endm
.globl trnm_worker_journal_replace_utf8_view_v2
.type trnm_worker_journal_replace_utf8_view_v2,@function
trnm_worker_journal_replace_utf8_view_v2:
 test rsi,rsi
 jz wjr_utf8_bad_argument
 test rdx,rdx
 jz wjr_utf8_bad_argument
 WJR_UTF8_OWNER
 lea rax,[rdi+4096]
 mov [rsi],rax
 mov rax,[rdi+24]
 mov [rdx],rax
 xor eax,eax
 ret
.size trnm_worker_journal_replace_utf8_view_v2,.-trnm_worker_journal_replace_utf8_view_v2
.globl trnm_worker_journal_replace_utf8_context_v2
.type trnm_worker_journal_replace_utf8_context_v2,@function
trnm_worker_journal_replace_utf8_context_v2:
 test rsi,rsi
 jz wjr_utf8_bad_argument
 WJR_UTF8_OWNER
 mov rax,[rdi+24]
 mov [rsi],rax
 mov rax,[rdi+112]
 mov [rsi+8],rax
 mov rax,[rdi+120]
 mov [rsi+16],rax
 mov rax,[rdi+40]
 mov [rsi+24],rax
 mov rax,[rdi+56]
 mov [rsi+32],rax
 mov rax,[rdi+8]
 mov [rsi+40],rax
 xor eax,eax
 ret
.size trnm_worker_journal_replace_utf8_context_v2,.-trnm_worker_journal_replace_utf8_context_v2
.globl trnm_worker_journal_replace_utf8_release_v2
.type trnm_worker_journal_replace_utf8_release_v2,@function
trnm_worker_journal_replace_utf8_release_v2:
 WJR_UTF8_OWNER
 jmp wjr_read_release
.size trnm_worker_journal_replace_utf8_release_v2,.-trnm_worker_journal_replace_utf8_release_v2
wjr_utf8_bad_argument:
 movabs rax,WJR_ABI+1
 ret
wjr_utf8_bad_owner:
 movabs rax,WJR_ABI+2
 ret

.include "normal_linux_x64.inc"
/* Lock head shares the writer's exact file image/state. */
.section .wjl_rx,"ax",@progbits
.balign 4096
.globl wjr_lock_image
.hidden wjr_lock_image
wjr_lock_image:
.incbin "lock-image.head"
/* Raw acquisition retains its own qualified reader/file image. */
.section .wjr_read_rx,"ax",@progbits
.balign 4096
.globl wjr_reader_image
.hidden wjr_reader_image
wjr_reader_image:
.incbin "reader-image.rx"
.section .wjr_read_rw,"aw",@progbits
.balign 4096
.globl wjr_reader_state
.hidden wjr_reader_state
wjr_reader_state:
.incbin "reader-image.rw"
.section .note.GNU-stack,"",@progbits
