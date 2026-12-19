/* Worker journal read_raw/read_locked, Linux x86-64 private owner.
 * The complete qualified journal_file image is embedded without alteration.
 * Calls below enter that image; its single real statx cache is shared.
 * Native allocation/read-buffer strategy is deliberately explicit in README.
 */
.intel_syntax noprefix
.text
.globl _start
.set RESULT_MAGIC,0x3330305741524a57
.set FILE_MAGIC,0x31454c49464a5754
.set MAX_BYTES,67108864
.set READ_LIMIT,67108865
.set DATA_AT,4096
.set RESULT_BYTES,67117056
.set MAX_RECORDS,100000
.set CHUNK_BYTES,65536
.set STDIOTAG,0x100000000
.set SEMANTICTAG,0x300000000
.set ABITAG,0x400000000
.set ALLOCTAG,0x500000000
.set UTF8TAG,0x600000000
.set FILE_OPEN,1768
.set FILE_LOCK,3304
.set FILE_CHECK,4072
.set FILE_RELEASE,5096
.set FILE_METADATA,5608
.set FILE_STDOUT_WRITE,6120
.set FILE_ORDINARY_INIT,7400
.set FILE_STDIN_READ,7912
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
.macro CHECK_RESULT failure
 test rdi,rdi
 jz \failure
 movabs rax,RESULT_MAGIC
 cmp [rdi],rax
 jne \failure
.endm

/* Ordinary process transport: one file owner and one result owner.
 * Request32; response192 followed only by the returned chunk payload.
 * The transport's 64KiB chunk limit is never a journal data limit.
 */
_start:
 call file_image+FILE_ORDINARY_INIT
 xor r12d,r12d
 xor r13d,r13d
 cmp qword ptr [rsp],1
 jne protocol_failure
 sub rsp,74000
 lea rbx,[rsp+65792]
 mov qword ptr [rbx],0
 mov qword ptr [rbx+8],0
normal_request:
 mov rdi,rbx
 mov rsi,rsp
 mov edx,1
 call file_image+FILE_STDIN_READ
 test rax,rax
 jz normal_eof
 cmp rax,1
 jne protocol_failure
 lea rsi,[rsp+1]
 mov edx,31
 call read_exact
 cmp eax,1
 jne protocol_failure
 mov qword ptr [rsp+48],-1
 mov qword ptr [rsp+56],-1
 mov qword ptr [rsp+80],0
 mov qword ptr [rsp+88],0
 cmp qword ptr [rsp],1
 je normal_raw
 cmp qword ptr [rsp],2
 je normal_open
 cmp qword ptr [rsp+24],0
 jne protocol_failure
 cmp qword ptr [rsp],4
 je normal_chunk
 cmp qword ptr [rsp+16],0
 jne protocol_failure
 cmp qword ptr [rsp],7
 je normal_seek
 cmp qword ptr [rsp],8
 je normal_lock
 cmp qword ptr [rsp+8],0
 jne protocol_failure
 cmp qword ptr [rsp],3
 je normal_locked
 cmp qword ptr [rsp],5
 je normal_result_release
 cmp qword ptr [rsp],6
 je normal_file_release
 cmp qword ptr [rsp],9
 je normal_check
 cmp qword ptr [rsp],10
 je normal_snapshot
 jmp protocol_failure
normal_raw:
 test r13,r13
 jnz protocol_failure
 cmp qword ptr [rsp+8],0
 jne protocol_failure
 cmp qword ptr [rsp+16],0
 jne protocol_failure
 jmp normal_path
normal_open:
 test r12,r12
 jnz protocol_failure
 cmp qword ptr [rsp+8],1
 ja protocol_failure
 cmp qword ptr [rsp+16],1
 ja protocol_failure
normal_path:
 mov r14,[rsp+24]
 mov rsi,r14
 inc rsi
 jz execution_failure
 test rsi,rsi
 js execution_failure
 mov [rsp+232],rsi
 xor edi,edi
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 cmp rax,-4095
 jae execution_failure
 mov r15,rax
 mov rsi,r15
 mov rdx,r14
 call read_exact
 cmp eax,1
 jne protocol_failure
 mov rdi,r15
 mov rsi,r14
 cmp qword ptr [rsp],1
 je normal_raw_call
 mov rdx,[rsp+8]
 mov rcx,[rsp+16]
 lea r8,[rsp+224]
 call file_image+FILE_OPEN
 test rax,rax
 jnz normal_path_done
 mov r12,[rsp+224]
 jmp normal_path_done
normal_raw_call:
 lea rdx,[rsp+224]
 lea rcx,[rsp+48]
 call wjr_read_raw
 test rax,rax
 jz normal_raw_owned
 movabs rdx,UTF8TAG
 cmp rax,rdx
 jne normal_path_done
normal_raw_owned:
 mov r13,[rsp+224]
normal_path_done:
 mov [rsp+40],rax
 mov rdi,r15
 mov rsi,[rsp+232]
 mov eax,11
 syscall
 test rax,rax
 jnz execution_failure
 mov rax,[rsp+40]
 jmp normal_publish
normal_locked:
 test r12,r12
 jz protocol_failure
 test r13,r13
 jnz protocol_failure
 mov rdi,r12
 lea rsi,[rsp+224]
 lea rdx,[rsp+48]
 call wjr_read_locked
 test rax,rax
 jz normal_locked_owned
 movabs rdx,UTF8TAG
 cmp rax,rdx
 jne normal_publish
normal_locked_owned:
 mov r13,[rsp+224]
 jmp normal_publish
normal_chunk:
 test r13,r13
 jz protocol_failure
 cmp qword ptr [rsp+16],CHUNK_BYTES
 ja protocol_failure
 mov rdi,r13
 mov rsi,[rsp+8]
 lea rdx,[rsp+256]
 mov rcx,[rsp+16]
 lea r8,[rsp+80]
 call wjr_copy_chunk
 jmp normal_publish
normal_result_release:
 test r13,r13
 jz protocol_failure
 mov rdi,r13
 call wjr_release
 test rax,rax
 jnz normal_publish
 xor r13d,r13d
 jmp normal_publish
normal_file_release:
 test r12,r12
 jz protocol_failure
 mov rdi,r12
 call file_image+FILE_RELEASE
 test rax,rax
 jnz normal_publish
 xor r12d,r12d
 jmp normal_publish
normal_seek:
 test r12,r12
 jz protocol_failure
 mov rdi,[r12+16]
 mov rsi,[rsp+8]
 xor edx,edx
 mov eax,8
 syscall
 test rax,rax
 js normal_seek_error
 mov [rsp+88],rax
 xor eax,eax
 jmp normal_publish
normal_seek_error:
 call stdio_error
 jmp normal_publish
normal_lock:
 test r12,r12
 jz protocol_failure
 cmp qword ptr [rsp+8],1
 ja protocol_failure
 mov rdi,r12
 mov rsi,[rsp+8]
 call file_image+FILE_LOCK
 jmp normal_publish
normal_check:
 test r12,r12
 jz protocol_failure
 mov rdi,r12
 call file_image+FILE_CHECK
 jmp normal_publish
normal_snapshot:
 test r13,r13
 jz protocol_failure
 xor eax,eax
normal_publish:
 mov [rsp+40],rax
 movabs rax,0x3330305053524a57
 mov [rsp+32],rax
 xor eax,eax
 test r12,r12
 setnz al
 mov [rsp+64],rax
 xor eax,eax
 test r13,r13
 setnz al
 mov [rsp+72],rax
 lea rdi,[rsp+96]
 xor eax,eax
 mov ecx,16
 cld
 rep stosq
 test r13,r13
 jz normal_write
 mov rdi,r13
 lea rsi,[rsp+96]
 call wjr_snapshot
 test rax,rax
 jnz execution_failure
normal_write:
 lea rsi,[rsp+32]
 mov edx,192
 call file_image+FILE_STDOUT_WRITE
 test rax,rax
 jnz execution_failure
 lea rsi,[rsp+256]
 mov rdx,[rsp+80]
 call file_image+FILE_STDOUT_WRITE
 test rax,rax
 jnz execution_failure
 jmp normal_request
normal_eof:
success_exit:
 xor edi,edi
 jmp normal_cleanup_exit
read_exact:
 push r12
 push r13
 push r14
 mov r12,rsi
 mov r13,rdx
 mov r14,rdx
read_more:
 test r13,r13
 jz read_done
 mov rdi,rbx
 mov rsi,r12
 mov rdx,r13
 call file_image+FILE_STDIN_READ
 cmp rax,-4
 je read_more
 test rax,rax
 js read_error
 jz read_eof
 add r12,rax
 sub r13,rax
 jmp read_more
read_eof:
 xor eax,eax
 cmp r13,r14
 je read_return
 mov eax,2
 jmp read_return
read_error:
 mov eax,3
 jmp read_return
read_done:
 mov eax,1
read_return:
 pop r14
 pop r13
 pop r12
 ret
protocol_failure:
 mov edi,64
 jmp normal_cleanup_exit
execution_failure:
 mov edi,71
normal_cleanup_exit:
 mov ebp,edi
 and rsp,-16
 test r13,r13
 jz normal_cleanup_file
 mov rdi,r13
 call wjr_release
 test rax,rax
 jz normal_cleanup_file
 mov ebp,71
normal_cleanup_file:
 test r12,r12
 jz normal_cleanup_done
 mov rdi,r12
 call file_image+FILE_RELEASE
 test rax,rax
 jz normal_cleanup_done
 mov ebp,71
normal_cleanup_done:
 mov edi,ebp
exit_process:
 mov eax,231
 syscall
 ud2

/* New private reader: status 0 or UTF8TAG publishes an owned result.
 * Only std::io ENOENT becomes a successful independent empty result.
 */
.org 0x800
wjr_read_raw:
 test rdx,rdx
 jz argument_error
 test rcx,rcx
 jz argument_error
 SAVE 56
 mov r12,rdx
 mov r13,rcx
 mov qword ptr [rsp],0
 mov qword ptr [rsp+8],0
 xor edx,edx
 xor ecx,ecx
 lea r8,[rsp]
 call file_image+FILE_OPEN
 test rax,rax
 jz raw_lock
 movabs rdx,STDIOTAG+2
 cmp rax,rdx
 jne raw_return
 call empty_result
 test rax,rax
 jnz raw_return
 mov [r12],rdx
 jmp raw_return
raw_lock:
 mov rdi,[rsp]
 xor esi,esi
 call file_image+FILE_LOCK
 test rax,rax
 jnz raw_file_cleanup
 mov rdi,[rsp]
 call file_image+FILE_CHECK
 test rax,rax
 jnz raw_file_cleanup
 mov rdi,[rsp]
 lea rsi,[rsp+8]
 mov rdx,r13
 call wjr_read_locked
 test rax,rax
 jz raw_after_read
 movabs rdx,UTF8TAG
 cmp rax,rdx
 jne raw_file_cleanup
 /* Original read_locked failure skips the final named-file check. Drop the
  * actual File before publishing this independent failed byte allocation. */
 mov [rsp+16],rax
 mov rdi,[rsp]
 call file_image+FILE_RELEASE
 test rax,rax
 jnz cleanup_fatal
 mov rdx,[rsp+8]
 mov [r12],rdx
 mov rax,[rsp+16]
 jmp raw_return
raw_after_read:
 mov rdi,[rsp]
 call file_image+FILE_CHECK
 test rax,rax
 jnz raw_result_cleanup
 mov rdi,[rsp]
 call file_image+FILE_RELEASE
 test rax,rax
 jnz cleanup_fatal
 mov rdx,[rsp+8]
 mov [r12],rdx
 xor eax,eax
 jmp raw_return
raw_result_cleanup:
 mov [rsp+16],rax
 mov rdi,[rsp+8]
 call wjr_release
 test rax,rax
 jnz cleanup_fatal
 mov rax,[rsp+16]
raw_file_cleanup:
 mov [rsp+16],rax
 mov rdi,[rsp]
 call file_image+FILE_RELEASE
 test rax,rax
 jnz cleanup_fatal
 mov rax,[rsp+16]
raw_return:
 RESTORE 56

/* read_locked(file_owner,out_result,utf8_detail).
 * Borrowed descriptor and its actual seek/read offset remain caller-owned.
 * Metadata cap -> seek0 -> bounded read -> actual byte cap -> terminalLF
 * -> full UTF8 validation -> Unicode nonblank records, in original order.
 */
.org 0xb00
wjr_read_locked:
 test rdi,rdi
 jz argument_error
 movabs rax,FILE_MAGIC
 cmp [rdi],rax
 jne argument_error
 mov rdi,[rdi+16]
locked_common:
 test rsi,rsi
 jz argument_error
 test rdx,rdx
 jz argument_error
 SAVE 216
 mov r12,rdi
 mov r13,rsi
 mov r14,rdx
 mov rdi,r12
 lea rsi,[rip+empty_path]
 mov edx,0x1000
 mov rcx,rsp
 call file_image+FILE_METADATA
 test rax,rax
 js locked_stdio
 cmp qword ptr [rsp+48],MAX_BYTES
 ja locked_capacity_early
 mov rdi,r12
 xor esi,esi
 xor edx,edx
 mov eax,8
 syscall
 test rax,rax
 js locked_stdio
 xor edi,edi
 mov esi,RESULT_BYTES
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 cmp rax,-4095
 jae locked_allocation
 mov r15,rax
 mov rdi,r15
 mov esi,RESULT_BYTES
 call initialize_result
 mov rax,[rsp+48]
 mov [r15+56],rax
 mov [r15+96],r12
 xor ebx,ebx
locked_read:
 cmp rbx,READ_LIMIT
 jae locked_validate
 mov edx,READ_LIMIT
 sub rdx,rbx
 cmp rdx,CHUNK_BYTES
 jbe locked_read_count
 mov edx,CHUNK_BYTES
locked_read_count:
 mov rdi,r12
 lea rsi,[r15+rbx+DATA_AT]
 inc qword ptr [r15+40]
 xor eax,eax
 syscall
 cmp rax,-4
 je locked_read
 test rax,rax
 js locked_read_error
 jz locked_validate
 add rbx,rax
 mov [r15+48],rbx
 jmp locked_read
locked_validate:
/* All bounded I/O has completed. Genuine HIA carries LF/UTF8/count state
 * over 64KiB spans and reports semantic failures only in original order.
 * result[32] and state[96] are private disjoint stack spans; metadata was
 * already captured in the result header. No caller checkpoint is trusted.
 */
 mov rdi,rsp
 xor eax,eax
 mov ecx,16
 cld
 rep stosq
 xor ebp,ebp
locked_validator_chunk:
 mov r12,rbx
 sub r12,rbp
 cmp r12,CHUNK_BYTES
 jbe locked_validator_count
 mov r12d,CHUNK_BYTES
locked_validator_count:
 mov qword ptr [rsp+32],0
 lea rax,[rbp+r12]
 cmp rax,rbx
 jne locked_validator_call
 mov qword ptr [rsp+32],1
locked_validator_call:
 lea rdi,[r15+rbp+DATA_AT]
 mov rsi,r12
 mov rdx,rsp
 mov ecx,32
 lea r8,[rsp+32]
 mov r9d,96
 call validator_image
 mov rdx,rax
 shr rdx,32
 jnz cleanup_fatal
 test eax,eax
 jz locked_validator_more
 cmp eax,1
 je locked_validator_done
 cmp eax,2
 je locked_capacity
 cmp eax,3
 je locked_incomplete
 cmp eax,4
 je locked_validator_utf8
 cmp eax,5
 je locked_records
 jmp cleanup_fatal
locked_validator_more:
 add rbp,r12
 cmp rbp,rbx
 jae cleanup_fatal
 jmp locked_validator_chunk
locked_validator_utf8:
 /* Genuine HIA has classified these exact already-read bytes. Preserve the
  * same mmap, including the original diagnostic, before private state dies.
  * No raw bytes are recopied and no native validation is invoked again. */
 mov rax,[rsp+16]
 mov [r15+112],rax
 mov rax,[rsp+24]
 mov [r15+120],rax
 mov [r15+24],rbx
 mov qword ptr [r15+72],1
 movabs rax,UTF8TAG
 mov [r15+104],rax
 mov rdi,r15
 mov rsi,[r15+8]
 mov edx,1
 mov eax,10
 syscall
 test rax,rax
 js locked_protection
 mov rax,[r15+112]
 mov [r14],rax
 mov rax,[r15+120]
 mov [r14+8],rax
 mov [r13],r15
 movabs rax,UTF8TAG
 jmp locked_return
locked_validator_done:
 add rbp,r12
 cmp rbp,rbx
 jne cleanup_fatal
 cmp [rsp],rbx
 jne cleanup_fatal
 mov rax,[rsp+8]
 mov [r15+32],rax
 mov [r15+24],rbx
 mov qword ptr [r15+72],1
 mov rdi,r15
 mov rsi,[r15+8]
 mov edx,1
 mov eax,10
 syscall
 test rax,rax
 js locked_protection
 mov [r13],r15
 xor eax,eax
 jmp locked_return
locked_capacity_early:
 movabs rax,SEMANTICTAG+8
 jmp locked_return
locked_capacity:
 movabs rax,SEMANTICTAG+8
 jmp locked_cleanup
locked_incomplete:
 movabs rax,SEMANTICTAG+9
 jmp locked_cleanup
locked_records:
 movabs rax,SEMANTICTAG+10
 jmp locked_cleanup
locked_read_error:
 call stdio_error
 jmp locked_cleanup
locked_protection:
 call allocation_error
locked_cleanup:
 mov [rsp+144],rax
 mov rdi,r15
 mov rsi,[r15+8]
 mov eax,11
 syscall
 test rax,rax
 jnz cleanup_fatal
 mov rax,[rsp+144]
 jmp locked_return
locked_stdio:
 call stdio_error
 jmp locked_return
locked_allocation:
 call allocation_error
locked_return:
 RESTORE 216

/* Internal result header initialization. Newly mapped pages are zero. */
initialize_result:
 movabs rax,RESULT_MAGIC
 mov [rdi],rax
 mov [rdi+8],rsi
 mov qword ptr [rdi+16],DATA_AT
 mov qword ptr [rdi+80],MAX_BYTES
 mov qword ptr [rdi+88],MAX_RECORDS
 mov qword ptr [rdi+96],-1
 ret

/* Missing path is successful empty data, with no FD/lock/name check. */
empty_result:
 push rbx
 xor edi,edi
 mov esi,8192
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 cmp rax,-4095
 jae empty_allocation
 mov rbx,rax
 mov rdi,rax
 mov esi,8192
 call initialize_result
 mov qword ptr [rbx+64],1
 mov qword ptr [rbx+72],1
 mov rdi,rbx
 mov esi,8192
 mov edx,1
 mov eax,10
 syscall
 test rax,rax
 js empty_protection
 mov rdx,rbx
 xor eax,eax
 pop rbx
 ret
empty_protection:
 call allocation_error
 push rax
 mov rdi,rbx
 mov esi,8192
 mov eax,11
 syscall
 test rax,rax
 jnz cleanup_fatal
 pop rax
 pop rbx
 ret
empty_allocation:
 call allocation_error
 pop rbx
 ret

/* Original File helper domain without an open_regular admission narrowing.
 * A borrowed live Unix descriptor is neither closed nor locked here.
 */
.org 0x1000
wjr_read_fd:
 test rdi,rdi
 js argument_error
 cmp rdi,0x7fffffff
 ja argument_error
 jmp locked_common

.org 0x1200
wjr_snapshot:
 CHECK_RESULT argument_error
 test rsi,rsi
 jz argument_error
 mov rdx,rdi
 mov rdi,rsi
 mov rsi,rdx
 mov ecx,16
 cld
 rep movsq
 xor eax,eax
 ret

.org 0x1300
wjr_view:
 CHECK_RESULT argument_error
 test rsi,rsi
 jz argument_error
 test rdx,rdx
 jz argument_error
 lea rax,[rdi+DATA_AT]
 mov [rsi],rax
 mov rax,[rdi+24]
 mov [rdx],rax
 xor eax,eax
 ret

/* copy_chunk(owner,offset,destination,capacity,out_written).
 * No bytes or out_written are changed on invalid private ABI.
 */
.org 0x1400
wjr_copy_chunk:
 CHECK_RESULT argument_error
 test r8,r8
 jz argument_error
 test rcx,rcx
 js argument_error
 jz chunk_span_valid
 test rdx,rdx
 jz argument_error
 mov rax,rdx
 add rax,rcx
 jc argument_error
chunk_span_valid:
 cmp rsi,[rdi+24]
 ja argument_error
 mov rax,[rdi+24]
 sub rax,rsi
 cmp rcx,rax
 cmova rcx,rax
 mov r9,rcx
 lea rsi,[rdi+rsi+DATA_AT]
 mov rdi,rdx
 cld
 rep movsb
 mov [r8],r9
 xor eax,eax
 ret

.org 0x1600
wjr_release:
 CHECK_RESULT argument_error
 mov rsi,[rdi+8]
 mov eax,11
 syscall
 test rax,rax
 js stdio_error
 xor eax,eax
 ret
argument_error:
 movabs rax,ABITAG
 ret
stdio_error:
 neg rax
 movabs rdx,STDIOTAG
 or rax,rdx
 ret
allocation_error:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
 ret
cleanup_fatal:
 sub rsp,64
 mov rdi,rsp
 xor eax,eax
 mov ecx,8
 cld
 rep stosq
 mov edi,6
 mov rsi,rsp
 xor edx,edx
 mov r10d,8
 mov eax,13
 syscall
 mov qword ptr [rsp+40],32
 mov edi,1
 lea rsi,[rsp+40]
 xor edx,edx
 mov r10d,8
 mov eax,14
 syscall
 mov eax,39
 syscall
 mov r8d,eax
 mov eax,186
 syscall
 mov esi,eax
 mov edi,r8d
 mov edx,6
 mov eax,234
 syscall
 mov edi,134
 jmp exit_process

/* Read-only empty name for AT_EMPTY_PATH metadata; semantic validation
 * above calls genuine HIA machine text rather than local ISA decoders.
 */
empty_path:
 .byte 0
/* Authoring places the exact relocation-free HIA .text in this zero span. */
.org 8192-232
validator_image:
.org 40960-232
file_image:
