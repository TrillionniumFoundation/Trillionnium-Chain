/* Complete append transaction. JSON and Unicode blank admission execute
 * genuine HIA policy. The reader and every file operation share one image. */
.intel_syntax noprefix
.text
.include "reader_offsets.inc"
.set STDIOTAG,0x100000000
.set SEMANTICTAG,0x300000000
.set ABITAG,0x400000000
.set ALLOCTAG,0x500000000
.set JSONTAG,0x900000000
.set APPEND_MAGIC,0x0032305050414a57

.macro SAVE amount
 push rbx
 push rbp
 push r12
 push r13
 push r14
 push r15
 sub rsp,\amount
.endm
.macro RESTORE amount
 add rsp,\amount
 pop r15
 pop r14
 pop r13
 pop r12
 pop rbp
 pop rbx
 ret
.endm

.globl trnm_worker_journal_append_v2
.type trnm_worker_journal_append_v2,@function
trnm_worker_journal_append_v2:
 test r9,r9
 jz wja_abi_error
 test r8,r8
 jz wja_abi_error
 test rsi,rsi
 js wja_abi_error
 test rcx,rcx
 js wja_abi_error
 test rdi,rdi
 jnz wja_path_pointer_ok
 test rsi,rsi
 jnz wja_abi_error
wja_path_pointer_ok:
 test rdx,rdx
 jnz wja_line_pointer_ok
 test rcx,rcx
 jnz wja_abi_error
wja_line_pointer_ok:
 SAVE 2408
 mov [rsp+120],r9
 mov qword ptr [r9],0
 mov qword ptr [rsp+2288],0
 mov [rsp],rdi
 mov [rsp+8],rsi
 mov [rsp+16],rdx
 mov [rsp+24],rcx
 mov [rsp+32],r8
 mov qword ptr [rsp+40],0
 mov qword ptr [rsp+48],0
 mov qword ptr [rsp+56],0
 mov qword ptr [rsp+104],0
 mov qword ptr [rsp+112],0
 mov rdi,r8
 xor eax,eax
 mov ecx,8
 cld
 rep stosq
 movabs rax,APPEND_MAGIC
 mov [r8],rax
 /* Entire CR/LF scan precedes Value parsing and every filesystem call. */
 mov rdi,[rsp+16]
 mov rsi,[rsp+24]
 lea rdx,[rsp+160]
 mov ecx,64
 lea r8,[rsp+224]
 mov r9d,2048
 mov qword ptr [rsp+224],0
 call wja2_policy_hia
 test rax,rax
 jz wja_parent
 cmp rax,25
 je wja_line_break_error
 mov edx,1
 jmp wja_json_error

wja_parent:
 mov rdi,[rsp]
 mov rsi,[rsp+8]
 call wjl_parent_length
 test rax,rax
 jnz wja_parent_prefix
 lea rdi,[rip+wja_dot]
 mov eax,1
 jmp wja_parent_selected
wja_parent_prefix:
 mov rdi,[rsp]
wja_parent_selected:
 mov [rsp+72],rdi
 mov [rsp+80],rax
 lea rsi,[rax+1]
 test rsi,rsi
 js wja_allocation_capacity
 mov [rsp+64],rsi
 xor edi,edi
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 cmp rax,-4095
 jae wja_allocation_errno
 mov [rsp+56],rax
 mov rdi,rax
 mov rsi,[rsp+72]
 mov rcx,[rsp+80]
 cld
 rep movsb
 mov byte ptr [rdi],0
 mov rdi,[rsp+56]
 mov [rsp+72],rdi
 mov rsi,[rsp+80]
 call wjl_create_dirs
 test rax,rax
 jnz wja_cleanup

 mov rdi,[rsp]
 mov rsi,[rsp+8]
 mov edx,1
 mov ecx,1
 lea r8,[rsp+40]
 call wja_file_open
 test rax,rax
 jnz wja_cleanup
 mov rdi,[rsp+40]
 mov esi,1
 call wja_file_lock
 test rax,rax
 jnz wja_cleanup
 mov rdi,[rsp+40]
 call wja_file_check
 test rax,rax
 jnz wja_cleanup
 mov rdi,[rsp+40]
 lea rsi,[rsp+48]
 lea rdx,[rsp+136]
 call wja_read_locked
 test rax,rax
 jz wja_read_view
 movabs rdx,0x600000000
 cmp rax,rdx
 jne wja_cleanup
 mov rdi,[rsp+32]
 mov rdx,[rsp+136]
 mov [rdi+48],rdx
 mov rdx,[rsp+144]
 mov [rdi+56],rdx
 mov qword ptr [rsp+2288],1
 mov qword ptr [rsp+2272],0
 mov rdx,[rsp+48]
 mov rdx,[rdx+24]
 mov [rsp+2280],rdx
 jmp wja_cleanup

wja_read_view:
 mov rdi,[rsp+48]
 lea rsi,[rsp+88]
 lea rdx,[rsp+96]
 call wja_reader_view
 test rax,rax
 jnz wja_cleanup
wja_history:
 mov r12,[rsp+88]
 mov r13,[rsp+96]
 mov r14,[rsp+112]
 cmp r14,r13
 jae wja_history_complete
 mov r15,r14
wja_find_lf:
 cmp r15,r13
 jae wja_internal_error
 cmp byte ptr [r12+r15],10
 je wja_history_span
 inc r15
 jmp wja_find_lf
wja_history_span:
 lea rax,[r15+1]
 mov [rsp+112],rax
 mov rsi,r15
 cmp rsi,r14
 je wja_history_ready
 cmp byte ptr [r12+rsi-1],13
 jne wja_history_ready
 dec rsi
wja_history_ready:
 sub rsi,r14
 mov [rsp+2272],r14
 mov [rsp+2280],rsi
 lea rdi,[r12+r14]
 lea rdx,[rsp+160]
 mov ecx,64
 lea r8,[rsp+224]
 mov r9d,2048
 mov qword ptr [rsp+224],1
 call wja2_policy_hia
 test rax,rax
 jz wja_history_record
 cmp rax,24
 je wja_history
 mov qword ptr [rsp+2288],2
 mov edx,2
 jmp wja_json_error
wja_history_record:
 inc qword ptr [rsp+104]
 jmp wja_history

wja_history_complete:
 /* Decode all history before the stricter append record count. */
 cmp qword ptr [rsp+104],100000
 jae wja_record_capacity
 mov rax,[rsp+96]
 add rax,[rsp+24]
 jc wja_length_overflow
 add rax,1
 jc wja_length_overflow
 cmp rax,67108864
 ja wja_byte_capacity
 mov rdi,[rsp+40]
 mov rdi,[rdi+16]
 xor esi,esi
 mov edx,2
 mov eax,8
 syscall
 test rax,rax
 js wja_stdio_errno
 mov rdi,[rsp+40]
 mov rdi,[rdi+16]
 mov rsi,[rsp+16]
 mov rdx,[rsp+24]
 call wja_write_all
 test rax,rax
 jnz wja_cleanup
 mov rdi,[rsp+40]
 mov rdi,[rdi+16]
 lea rsi,[rip+wja_newline]
 mov edx,1
 call wja_write_all
 test rax,rax
 jnz wja_cleanup
 mov rdi,[rsp+40]
 mov rdi,[rdi+16]
 call wja_sync_fd
 test rax,rax
 jnz wja_cleanup
 mov rdi,[rsp+40]
 call wja_file_check
 test rax,rax
 jnz wja_cleanup
 mov rdi,[rsp+72]
 call wja_sync_parent
 jmp wja_cleanup

wja_json_error:
 cmp rax,1
 jb wja_internal_error
 cmp rax,23
 ja wja_internal_error
 mov rdi,[rsp+32]
 mov [rdi+40],rdx
 mov rdx,[rsp+200]
 mov [rdi+8],rdx
 mov rdx,[rsp+208]
 mov [rdi+16],rdx
 mov rdx,[rsp+184]
 mov [rdi+24],rdx
 mov [rdi+32],rax
 movabs rdx,JSONTAG
 or rax,rdx
 jmp wja_cleanup
wja_line_break_error:
 movabs rax,SEMANTICTAG+11
 jmp wja_cleanup
wja_record_capacity:
 movabs rax,SEMANTICTAG+10
 jmp wja_cleanup
wja_length_overflow:
 movabs rax,SEMANTICTAG+12
 jmp wja_cleanup
wja_byte_capacity:
 movabs rax,SEMANTICTAG+8
 jmp wja_cleanup
wja_stdio_errno:
 neg rax
 movabs rdx,STDIOTAG
 or rax,rdx
 jmp wja_cleanup
wja_allocation_capacity:
 mov rax,-12
wja_allocation_errno:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
 jmp wja_cleanup
wja_internal_error:
 movabs rax,ABITAG
wja_cleanup:
 mov [rsp+128],rax
 mov rdi,[rsp+48]
 test rdi,rdi
 jz wja_cleanup_file
 /* Keep only an authentic failed read/line until the original File and
  * parent allocations have completed their existing cleanup sequence. */
 cmp qword ptr [rsp+2288],0
 jne wja_cleanup_file
 call wja_reader_release
 test rax,rax
 jz wja_cleanup_file
 cmp qword ptr [rsp+128],0
 jne wja_cleanup_file
 mov [rsp+128],rax
wja_cleanup_file:
 mov rdi,[rsp+40]
 test rdi,rdi
 jz wja_cleanup_parent
 call wja_file_release
 test rax,rax
 jz wja_cleanup_parent
 cmp qword ptr [rsp+128],0
 jne wja_cleanup_parent
 mov [rsp+128],rax
wja_cleanup_parent:
 mov rdi,[rsp+56]
 test rdi,rdi
 jz wja_return
 mov rsi,[rsp+64]
 mov eax,11
 syscall
 test rax,rax
 jz wja_return
 cmp qword ptr [rsp+128],0
 jne wja_return
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
 mov [rsp+128],rax
wja_return:
 cmp qword ptr [rsp+2288],0
 je wja_return_status
 mov rdi,[rsp+48]
 mov rsi,[rsp+2288]
 mov rdx,[rsp+2272]
 mov rcx,[rsp+2280]
 mov r8,[rsp+128]
 mov r9,[rsp+32]
 call wja2_seal_diagnostic
 test rax,rax
 jnz wja2_drop_failed_seal
 mov rdx,[rsp+120]
 mov rcx,[rsp+48]
 mov [rdx],rcx
 jmp wja_return_status
wja2_drop_failed_seal:
 /* This new owner-construction failure is explicit. It is never normalized
  * into a synthetic UTF-8/Serde error or a successful transaction. */
 mov [rsp+128],rax
 mov rdi,[rsp+48]
 test rdi,rdi
 jz wja_return_status
 call wja_reader_release
wja_return_status:
 mov rax,[rsp+128]
 RESTORE 2408
.size trnm_worker_journal_append_v2,.-trnm_worker_journal_append_v2
wja_abi_error:
 movabs rax,ABITAG
 ret

/* Each write_all call retains its independent original slice boundary. */
wja_write_all:
 SAVE 8
 mov r12,rdi
 mov r13,rsi
 mov r14,rdx
wja_write_more:
 test r14,r14
 jz wja_write_done
 mov rdi,r12
 mov rsi,r13
 mov rdx,r14
 mov eax,1
 syscall
 cmp rax,-4
 je wja_write_more
 test rax,rax
 js wja_write_errno
 jz wja_write_zero
 add r13,rax
 sub r14,rax
 jmp wja_write_more
wja_write_done:
 xor eax,eax
 jmp wja_write_return
wja_write_zero:
 movabs rax,STDIOTAG+0x10000
 jmp wja_write_return
wja_write_errno:
 neg rax
 movabs rdx,STDIOTAG
 or rax,rdx
wja_write_return:
 RESTORE 8

wja_sync_fd:
 mov eax,74
 syscall
 cmp rax,-4
 je wja_sync_fd
 test rax,rax
 jns wja_sync_ok
 neg rax
 movabs rdx,STDIOTAG
 or rax,rdx
 ret
wja_sync_ok:
 xor eax,eax
 ret

wja_sync_parent:
 SAVE 8
 mov r12,rdi
wja_parent_open:
 mov edi,-100
 mov rsi,r12
 mov edx,0x80000
 xor r10d,r10d
 mov eax,257
 syscall
 cmp rax,-4
 je wja_parent_open
 test rax,rax
 js wja_parent_errno
 mov r12,rax
 mov rdi,r12
 call wja_sync_fd
 mov r13,rax
 mov rdi,r12
 call wja_file_close
 mov rax,r13
 jmp wja_parent_return
wja_parent_errno:
 neg rax
 movabs rdx,STDIOTAG
 or rax,rdx
wja_parent_return:
 RESTORE 8

wja_dot:
 .asciz "."
wja_newline:
 .byte 10

/* The extracted directory implementation is bound to frozen lock source. */
.include "directory_helpers.inc"
/* The v3 raw result owns one mmap. Its first 128 bytes and all raw data
 * remain unchanged. Only the unused second 128 bytes are initialized here,
 * before publication, and the complete header is returned to read-only.
 * Thus checked release remains one unchanged munmap, including retry. */
.set WJA2_RAW_MAGIC,0x3330305741524a57
.set WJA2_CONTEXT_MAGIC,0x0032305844414a57
.set WJA2_UTF8TAG,0x600000000
.set WJA2_RAW_ALLOCATION,67117056
wja2_seal_diagnostic:
 SAVE 8
 mov r12,rdi
 mov r13,rsi
 mov r14,rdx
 mov r15,rcx
 mov rbx,r8
 mov rbp,r9
 test r12,r12
 jz wja2_seal_bad
 movabs rax,WJA2_RAW_MAGIC
 cmp [r12],rax
 jne wja2_seal_bad
 cmp qword ptr [r12+8],WJA2_RAW_ALLOCATION
 jne wja2_seal_bad
 cmp qword ptr [r12+24],67108864
 ja wja2_seal_bad
 cmp qword ptr [r12+72],1
 jne wja2_seal_bad
 cmp qword ptr [r12+128],0
 jne wja2_seal_bad
 cmp r14,[r12+24]
 ja wja2_seal_bad
 mov rax,[r12+24]
 sub rax,r14
 cmp r15,rax
 ja wja2_seal_bad
 movabs rax,APPEND_MAGIC
 cmp [rbp],rax
 jne wja2_seal_bad
 cmp r13,1
 je wja2_seal_utf8
 cmp r13,2
 jne wja2_seal_bad
 cmp qword ptr [r12+104],0
 jne wja2_seal_bad
 mov rax,rbx
 shr rax,32
 cmp rax,9
 jne wja2_seal_bad
 mov eax,ebx
 cmp rax,1
 jb wja2_seal_bad
 cmp rax,23
 ja wja2_seal_bad
 cmp [rbp+32],rax
 jne wja2_seal_bad
 cmp qword ptr [rbp+40],2
 jne wja2_seal_bad
 jmp wja2_seal_header
wja2_seal_utf8:
 movabs rax,WJA2_UTF8TAG
 cmp rbx,rax
 jne wja2_seal_bad
 cmp [r12+104],rax
 jne wja2_seal_bad
 test r14,r14
 jnz wja2_seal_bad
 cmp r15,[r12+24]
 jne wja2_seal_bad
 mov rax,[r12+112]
 cmp [rbp+48],rax
 jne wja2_seal_bad
 mov rax,[r12+120]
 cmp [rbp+56],rax
 jne wja2_seal_bad
wja2_seal_header:
 mov rdi,r12
 mov esi,4096
 mov edx,3
 mov eax,10
 syscall
 test rax,rax
 js wja2_seal_errno
 movabs rax,WJA2_CONTEXT_MAGIC
 mov [r12+128],rax
 mov [r12+136],r13
 mov rax,[r12+24]
 mov [r12+144],rax
 mov [r12+152],r14
 mov [r12+160],r15
 mov rax,[r12+40]
 mov [r12+168],rax
 mov rax,[r12+56]
 mov [r12+176],rax
 mov rax,[r12+8]
 mov [r12+184],rax
 mov [r12+192],rbx
 lea rsi,[rbp+8]
 lea rdi,[r12+200]
 mov ecx,7
 cld
 rep movsq
 mov rdi,r12
 mov esi,4096
 mov edx,1
 mov eax,10
 syscall
 test rax,rax
 js wja2_seal_errno
 xor eax,eax
 jmp wja2_seal_return
wja2_seal_bad:
 movabs rax,ABITAG+2
 jmp wja2_seal_return
wja2_seal_errno:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
wja2_seal_return:
 RESTORE 8

/* These accessors accept only their caller's live exclusive token. They do
 * not authenticate arbitrary addresses and do not permit token copying. */
.macro WJA2_CHECK_OWNER
 test rdi,rdi
 jz wja2_bad_owner
 movabs rax,WJA2_RAW_MAGIC
 cmp [rdi],rax
 jne wja2_bad_owner
 movabs rax,WJA2_CONTEXT_MAGIC
 cmp [rdi+128],rax
 jne wja2_bad_owner
 cmp qword ptr [rdi+8],WJA2_RAW_ALLOCATION
 jne wja2_bad_owner
 mov rax,[rdi+144]
 cmp [rdi+24],rax
 jne wja2_bad_owner
 cmp rax,67108864
 ja wja2_bad_owner
 cmp [rdi+152],rax
 ja wja2_bad_owner
 sub rax,[rdi+152]
 cmp [rdi+160],rax
 ja wja2_bad_owner
.endm

.globl trnm_worker_journal_append_diagnostic_view_v2
.type trnm_worker_journal_append_diagnostic_view_v2,@function
trnm_worker_journal_append_diagnostic_view_v2:
 test rsi,rsi
 jz wja2_bad_argument
 test rdx,rdx
 jz wja2_bad_argument
 WJA2_CHECK_OWNER
 mov rax,[rdi+152]
 lea rax,[rdi+rax+4096]
 mov [rsi],rax
 mov rax,[rdi+160]
 mov [rdx],rax
 xor eax,eax
 ret
.size trnm_worker_journal_append_diagnostic_view_v2,.-trnm_worker_journal_append_diagnostic_view_v2

.globl trnm_worker_journal_append_diagnostic_context_v2
.type trnm_worker_journal_append_diagnostic_context_v2,@function
trnm_worker_journal_append_diagnostic_context_v2:
 test rsi,rsi
 jz wja2_bad_argument
 WJA2_CHECK_OWNER
 mov rax,rsi
 lea rsi,[rdi+128]
 mov rdi,rax
 mov ecx,16
 cld
 rep movsq
 xor eax,eax
 ret
.size trnm_worker_journal_append_diagnostic_context_v2,.-trnm_worker_journal_append_diagnostic_context_v2

.globl trnm_worker_journal_append_diagnostic_release_v2
.type trnm_worker_journal_append_diagnostic_release_v2,@function
trnm_worker_journal_append_diagnostic_release_v2:
 WJA2_CHECK_OWNER
 jmp wja_reader_release
.size trnm_worker_journal_append_diagnostic_release_v2,.-trnm_worker_journal_append_diagnostic_release_v2
wja2_bad_argument:
 movabs rax,ABITAG+1
 ret
wja2_bad_owner:
 movabs rax,ABITAG+2
 ret


.section .wja2_read_rx,"ax",@progbits
.balign 4096
.globl wja2_reader_image
.hidden wja2_reader_image
wja2_reader_image:
.incbin "reader-image.rx"
.section .wja2_read_rw,"aw",@progbits
.balign 4096
.globl wja2_reader_state
.hidden wja2_reader_state
wja2_reader_state:
.incbin "reader-image.rw"
.section .note.GNU-stack,"",@progbits
