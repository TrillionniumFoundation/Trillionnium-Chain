/* Complete retained Worker journal open/lock/name-check operations.
 * Linux x86-64 private owner. Actual kernel metadata, FD and flock authority.
 * The statx availability byte mirrors Rust 1.95 process-global relaxed state.
 * Raw Unix path bytes are copied, never interpreted as UTF-8.
 */
.intel_syntax noprefix
.text
.globl _start
.set MAGIC,0x31454c49464a5754
.set PATH_AT,256
.set STDIOTAG,0x100000000
.set RUSTIXTAG,0x200000000
.set SEMANTICTAG,0x300000000
.set ABITAG,0x400000000
.set ALLOCTAG,0x500000000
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
.macro CHECK failure
 test rdi,rdi
 jz \failure
 movabs rax,MAGIC
 cmp [rdi],rax
 jne \failure
.endm
_start:
 call ordinary_init
 xor r12d,r12d
 cmp qword ptr [rsp],1
 jne protocol_failure
 sub rsp,8464
 lea rbx,[rsp+256]
 mov qword ptr [rbx],0
 mov qword ptr [rbx+8],0
normal_request:
 mov rdi,rbx
 lea rsi,[rsp]
 mov edx,1
 call ordinary_stdin_read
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
 cmp qword ptr [rsp],1
 je normal_open
 cmp qword ptr [rsp],7
 je normal_named_path
 cmp qword ptr [rsp+16],0
 jne protocol_failure
 cmp qword ptr [rsp+24],0
 jne protocol_failure
 test r12,r12
 jz protocol_failure
 mov rdi,r12
 mov rsi,[rsp+8]
 cmp qword ptr [rsp],2
 je normal_try
 cmp qword ptr [rsp],3
 je normal_lock
 test rsi,rsi
 jnz protocol_failure
 cmp qword ptr [rsp],4
 je normal_check
 cmp qword ptr [rsp],5
 je normal_snapshot
 cmp qword ptr [rsp],6
 je normal_release
 jmp protocol_failure
normal_open:
 test r12,r12
 jnz protocol_failure
 cmp qword ptr [rsp+8],1
 ja protocol_failure
 cmp qword ptr [rsp+16],1
 ja protocol_failure
 jmp normal_path_read
normal_named_path:
 test r12,r12
 jz protocol_failure
 cmp qword ptr [rsp+8],0
 jne protocol_failure
 cmp qword ptr [rsp+16],0
 jne protocol_failure
normal_path_read:
 mov r14,[rsp+24]
 mov rsi,r14
 inc rsi
 jz execution_failure
 test rsi,rsi
 js execution_failure
 mov [rsp+208],rsi
 xor edi,edi
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 cmp rax,-4095
 jae execution_failure
 mov r13,rax
 mov rsi,r13
 mov rdx,r14
 call read_exact
 cmp eax,1
 jne protocol_failure
 cmp qword ptr [rsp],7
 je normal_named_call
 mov rdi,r13
 mov rsi,r14
 mov rdx,[rsp+8]
 mov rcx,[rsp+16]
 lea r8,[rsp+192]
 call wjf_open
 mov [rsp+40],rax
 test rax,rax
 jnz normal_open_release
 mov r12,[rsp+192]
 jmp normal_open_release
normal_named_call:
 mov rdi,r12
 mov rsi,r13
 mov rdx,r14
 call wjf_check_named_at
 mov [rsp+40],rax
normal_open_release:
 mov rdi,r13
 mov rsi,[rsp+208]
 mov eax,11
 syscall
 test rax,rax
 jnz execution_failure
 mov rax,[rsp+40]
 jmp normal_publish
normal_try:
 cmp rsi,1
 ja protocol_failure
 lea rdx,[rsp+48]
 call wjf_try_lock
 jmp normal_publish
normal_lock:
 cmp rsi,1
 ja protocol_failure
 call wjf_lock_for_io
 jmp normal_publish
normal_check:
 call wjf_check_named
 jmp normal_publish
normal_snapshot:
 xor eax,eax
 jmp normal_publish
normal_release:
 call wjf_release
 test rax,rax
 jnz normal_publish
 xor r12d,r12d
normal_publish:
 mov [rsp+40],rax
 movabs rax,0x3130454c49464a57
 mov [rsp+32],rax
 mov qword ptr [rsp+56],0
 lea rdi,[rsp+64]
 xor eax,eax
 mov ecx,16
 cld
 rep stosq
 test r12,r12
 jz normal_write
 mov qword ptr [rsp+56],1
 mov rdi,r12
 lea rsi,[rsp+64]
 call wjf_snapshot
 test rax,rax
 jnz execution_failure
normal_write:
 lea rsi,[rsp+32]
 mov edx,160
 call ordinary_stdout_write
 test rax,rax
 jnz execution_failure
 jmp normal_request
normal_eof:
success_exit:
 xor edi,edi
 jmp normal_cleanup_exit
/* Rust read_exact over its buffered stdin: retry EINTR, preserve raw EBADF
 * as EOF, return3 on other input errors. Restore process owner registers
 * before the caller chooses the original framing exit64 and cleanup. */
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
 call ordinary_stdin_read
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
 test r12,r12
 jz normal_cleanup_done
 mov rdi,r12
 call wjf_release
 test rax,rax
 jz normal_cleanup_done
 mov ebp,71
normal_cleanup_done:
 mov edi,ebp
exit_process:
 mov eax,231
 syscall
 ud2

/* open(path,len,writable,create,out_owner), out unchanged on any refusal. */
.org 0x600
wjf_open:
 cmp rdx,1
 ja argument_error
 cmp rcx,1
 ja argument_error
 test r8,r8
 jz argument_error
 test rsi,rsi
 js argument_error
 test rsi,rsi
 jz open_path_valid
 test rdi,rdi
 jz argument_error
 xor eax,eax
open_nul_scan:
 cmp byte ptr [rdi+rax],0
 je open_nul
 inc rax
 cmp rax,rsi
 jb open_nul_scan
open_path_valid:
 test rcx,rcx
 jz open_options_valid
 test rdx,rdx
 jz open_creation
open_options_valid:
 mov rax,rsi
 add rax,PATH_AT+1
 jc argument_error
 test rax,rax
 js argument_error
 SAVE 184
 mov r12,rdi
 mov r13,rsi
 mov r14,rdx
 mov r15,rcx
 mov rbp,r8
 mov [rsp+152],rax
 xor edi,edi
 mov rsi,rax
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 cmp rax,-4095
 jae open_alloc_error
 mov rbx,rax
 movabs rdx,MAGIC
 mov [rbx],rdx
 mov rax,[rsp+152]
 mov [rbx+8],rax
 mov qword ptr [rbx+16],-1
 mov [rbx+24],r13
 mov [rbx+32],r14
 mov [rbx+40],r15
 lea rdi,[rbx+PATH_AT]
 mov rsi,r12
 mov rcx,r13
 cld
 rep movsb
 mov byte ptr [rdi],0
open_syscall:
 mov edi,-100
 lea rsi,[rbx+PATH_AT]
 mov edx,0xa0800
 test r14,r14
 jz open_flags_create
 or edx,2
open_flags_create:
 test r15,r15
 jz open_do
 or edx,0x40
open_do:
 mov r10d,0x180
 mov eax,257
 syscall
 cmp rax,-4
 je open_syscall
 test rax,rax
 js open_stdio_error
 mov [rbx+16],rax
 mov rdi,rax
 lea rsi,[rip+empty_path]
 mov edx,0x1000
 mov rcx,rsp
 call actual_metadata
 test rax,rax
 js open_stdio_error
 mov eax,dword ptr [rsp+24]
 and eax,0xf000
 cmp eax,0x8000
 jne open_nonregular
 cmp qword ptr [rsp+16],1
 jne open_policy
 mov eax,107
 syscall
 cmp eax,dword ptr [rsp+28]
 jne open_policy
 test dword ptr [rsp+24],0x12
 jnz open_policy
 mov rax,[rsp]
 mov [rbx+56],rax
 mov rax,[rsp+8]
 mov [rbx+64],rax
 mov eax,dword ptr [rsp+24]
 mov [rbx+72],rax
 mov rax,[rsp+16]
 mov [rbx+80],rax
 mov eax,dword ptr [rsp+28]
 mov [rbx+88],rax
 mov rax,[rsp+48]
 mov [rbx+96],rax
 mov [rbp],rbx
 xor eax,eax
 jmp open_return
open_nonregular:
 movabs rax,SEMANTICTAG+1
 jmp open_cleanup
open_policy:
 movabs rax,SEMANTICTAG+2
 jmp open_cleanup
open_stdio_error:
 neg rax
 movabs rdx,STDIOTAG
 or rax,rdx
open_cleanup:
 mov [rsp+160],rax
 mov rdi,[rbx+16]
 cmp rdi,-1
 je open_unmap
 call checked_file_close
open_unmap:
 mov rdi,rbx
 mov rsi,[rbx+8]
 mov eax,11
 syscall
 test rax,rax
 jnz fatal_runtime
 mov rax,[rsp+160]
 jmp open_return
open_alloc_error:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
open_return:
 RESTORE 184
open_nul:
 movabs rax,SEMANTICTAG+6
 ret
open_creation:
 movabs rax,SEMANTICTAG+7
 ret

/* try_lock(owner,exclusive,out_acquired); EAGAIN is success with acquired0. */
.org 0xa00
wjf_try_lock:
 CHECK argument_error
 cmp rsi,1
 ja argument_error
 test rdx,rdx
 jz argument_error
 cmp qword ptr [rdi+16],0
 jl argument_error
 mov r8,rdi
 mov r9,rdx
 mov r10,rsi
 inc qword ptr [r8+104]
 mov rdi,[r8+16]
 mov esi,5
 test r10,r10
 jz try_do
 mov esi,6
try_do:
 mov eax,73
 syscall
 test rax,rax
 js try_error
 lea rax,[r10+1]
 mov [r8+48],rax
 mov qword ptr [r9],1
 xor eax,eax
 ret
try_error:
 cmp rax,-11
 jne rustix_error
 mov qword ptr [r9],0
 xor eax,eax
 ret

/* One fixed 500ms deadline. The first flock precedes the deadline check. */
.org 0xc00
wjf_lock_for_io:
 CHECK argument_error
 cmp rsi,1
 ja argument_error
 cmp qword ptr [rdi+16],0
 jl argument_error
 SAVE 88
 mov r12,rdi
 mov r13,rsi
 inc qword ptr [r12+112]
 mov edi,1
 mov rsi,rsp
 mov eax,228
 syscall
 test rax,rax
 jnz fatal_runtime
 mov rax,[rsp]
 mov rdx,[rsp+8]
 add rdx,500000000
 cmp rdx,1000000000
 jb lock_deadline_set
 sub rdx,1000000000
 add rax,1
 jo fatal_runtime
lock_deadline_set:
 mov [rsp+16],rax
 mov [rsp+24],rdx
lock_attempt:
 mov rdi,r12
 mov rsi,r13
 lea rdx,[rsp+32]
 call wjf_try_lock
 test rax,rax
 jnz lock_return
 cmp qword ptr [rsp+32],0
 jne lock_success
 mov edi,1
 mov rsi,rsp
 mov eax,228
 syscall
 test rax,rax
 jnz fatal_runtime
 mov rax,[rsp]
 cmp rax,[rsp+16]
 jg lock_expired
 jl lock_sleep
 mov rax,[rsp+8]
 cmp rax,[rsp+24]
 jae lock_expired
lock_sleep:
 mov qword ptr [rsp+40],0
 mov qword ptr [rsp+48],1000000
lock_nanosleep:
 lea rdi,[rsp+40]
 lea rsi,[rsp+56]
 mov eax,35
 syscall
 test rax,rax
 jz lock_attempt
 cmp rax,-4
 jne fatal_runtime
 mov rax,[rsp+56]
 mov [rsp+40],rax
 mov rax,[rsp+64]
 mov [rsp+48],rax
 jmp lock_nanosleep
lock_expired:
 movabs rax,SEMANTICTAG+5
 jmp lock_return
lock_success:
 xor eax,eax
lock_return:
 RESTORE 88

/* Original order: named metadata, opened metadata, named regular, identity. */
.org 0xf00
wjf_check_named:
 CHECK argument_error
 cmp qword ptr [rdi+16],0
 jl argument_error
 lea rsi,[rdi+PATH_AT]
check_named_body:
 SAVE 296
 mov r12,rdi
 mov edi,-100
 mov edx,0x100
 mov rcx,rsp
 call actual_metadata
 test rax,rax
 js check_stdio
 mov rdi,[r12+16]
 lea rsi,[rip+empty_path]
 mov edx,0x1000
 lea rcx,[rsp+144]
 call actual_metadata
 test rax,rax
 js check_stdio
 mov eax,dword ptr [rsp+24]
 and eax,0xf000
 cmp eax,0x8000
 jne check_not_regular
 mov rax,[rsp]
 cmp rax,[rsp+144]
 jne check_replaced
 mov rax,[rsp+8]
 cmp rax,[rsp+152]
 jne check_replaced
 inc qword ptr [r12+120]
 xor eax,eax
 jmp check_return
check_stdio:
 neg rax
 movabs rdx,STDIOTAG
 or rax,rdx
 jmp check_return
check_not_regular:
 movabs rax,SEMANTICTAG+3
 jmp check_return
check_replaced:
 movabs rax,SEMANTICTAG+4
check_return:
 RESTORE 296

/* Sixteen raw observation words. They never replace actual metadata checks. */
.org 0x1200
wjf_snapshot:
 CHECK argument_error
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
wjf_release:
 CHECK argument_error
 push rbx
 mov rbx,rdi
 mov rdi,[rbx+16]
 cmp rdi,-1
 je release_unmap
 call checked_file_close
 mov qword ptr [rbx+16],-1
release_unmap:
 mov rdi,rbx
 mov rsi,[rbx+8]
 mov eax,11
 syscall
 pop rbx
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
rustix_error:
 neg rax
 movabs rdx,RUSTIXTAG
 or rax,rdx
 ret

/* Rust1.95 try_statx with actual process-global relaxed cache and probe.
 * Inputs dirfd,path,flags,destination. Output 0 or negative errno.
 * Normalized destination layout is the native x86-64 stat64 layout.
 */
.org 0x1500
actual_metadata:
 SAVE 280
 mov r12,rdi
 mov r13,rsi
 mov r14,rdx
 mov r15,rcx
 movzx ebp,byte ptr [rip+statx_state]
 cmp ebp,2
 je metadata_fallback
 mov rdi,rsp
 xor eax,eax
 mov ecx,32
 cld
 rep stosq
 mov rdi,r12
 mov rsi,r13
 mov rdx,r14
 mov r10d,0xfff
 mov r8,rsp
 mov eax,332
 syscall
 test rax,rax
 js metadata_statx_error
 test ebp,ebp
 jnz metadata_statx_convert
 mov byte ptr [rip+statx_state],1
metadata_statx_convert:
 /* gnu_dev_makedev: preserve every major/minor bit in Linux dev_t. */
 mov eax,dword ptr [rsp+136]
 mov edx,eax
 and eax,0xfff
 shl rax,8
 and rdx,-4096
 shl rdx,32
 or rax,rdx
 mov ecx,dword ptr [rsp+140]
 mov edx,ecx
 and ecx,0xff
 or rax,rcx
 and rdx,-256
 shl rdx,12
 or rax,rdx
 mov [r15],rax
 mov rax,[rsp+32]
 mov [r15+8],rax
 mov eax,dword ptr [rsp+16]
 mov [r15+16],rax
 movzx eax,word ptr [rsp+28]
 mov [r15+24],eax
 mov eax,dword ptr [rsp+20]
 mov [r15+28],eax
 mov rax,[rsp+40]
 mov [r15+48],rax
 xor eax,eax
 jmp metadata_return
metadata_statx_error:
 mov rbx,rax
 cmp byte ptr [rip+statx_state],1
 je metadata_first_error
 xor edi,edi
 xor esi,esi
 xor edx,edx
 mov r10d,0xfff
 xor r8d,r8d
 mov eax,332
 syscall
 cmp rax,-14
 jne metadata_unavailable
 mov byte ptr [rip+statx_state],1
metadata_first_error:
 mov rax,rbx
 jmp metadata_return
metadata_unavailable:
 mov byte ptr [rip+statx_state],2
metadata_fallback:
 cmp r14,0x1000
 jne metadata_lstat
 mov rdi,r12
 mov rsi,r15
 mov eax,5
 syscall
 jmp metadata_return
metadata_lstat:
 mov edi,-100
 mov rsi,r13
 mov rdx,r15
 mov r10d,0x100
 mov eax,262
 syscall
metadata_return:
 RESTORE 280

/* Rust LineWriter<StdoutRaw>::write_all followed by flush, with an empty
 * buffer at transaction entry. Write the complete prefix through the last
 * LF, then the remaining suffix. This distinction is observable on one-shot
 * real kernel errors (in particular EBADF accepted by StdoutRaw).
 * Returns0 success, negative actual errno or1 for original WriteZero.
 */
.org 0x1700
ordinary_stdout_write:
 push r12
 push r13
 push r14
 mov r12,rsi
 mov r13,rdx
 xor r14d,r14d
 xor ecx,ecx
ordinary_stdout_scan:
 cmp rcx,r13
 jae ordinary_stdout_prefix
 cmp byte ptr [r12+rcx],10
 jne ordinary_stdout_scan_next
 lea r14,[rcx+1]
ordinary_stdout_scan_next:
 inc rcx
 jmp ordinary_stdout_scan
ordinary_stdout_prefix:
 test r14,r14
 jz ordinary_stdout_suffix
 mov rsi,r12
 mov rdx,r14
 call ordinary_stdout_exact
 test rax,rax
 jnz ordinary_stdout_return
 add r12,r14
 sub r13,r14
ordinary_stdout_suffix:
 mov rsi,r12
 mov rdx,r13
 call ordinary_stdout_exact
ordinary_stdout_return:
 pop r14
 pop r13
 pop r12
 ret
ordinary_stdout_exact:
 test rdx,rdx
 jz ordinary_stdout_ok
 mov edi,1
 mov eax,1
 syscall
 cmp rax,-4
 je ordinary_stdout_exact
 cmp rax,-9
 je ordinary_stdout_ok
 test rax,rax
 js ordinary_stdout_error
 jz ordinary_stdout_zero
 add rsi,rax
 sub rdx,rax
 jmp ordinary_stdout_exact
ordinary_stdout_zero:
 mov eax,1
 ret
ordinary_stdout_ok:
 xor eax,eax
ordinary_stdout_error:
 ret

/* Same original debug File/OwnedFd destruction guard: pre-close EBADF
 * aborts. All actual close return values are ignored and never retried. */
.org 0x1900
checked_file_close:
 mov esi,1
 mov eax,72
 syscall
 cmp rax,-9
 je fatal_runtime
 mov eax,3
 syscall
 ret
fatal_runtime:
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
empty_path:
 .byte 0
/* Original named check also accepts a distinct path for the same File. */
.org 0x1a00
wjf_check_named_at:
 CHECK argument_error
 cmp qword ptr [rdi+16],0
 jl argument_error
 test rdx,rdx
 js argument_error
 test rdx,rdx
 jz named_at_valid
 test rsi,rsi
 jz argument_error
 xor eax,eax
named_at_scan:
 cmp byte ptr [rsi+rax],0
 je open_nul
 inc rax
 cmp rax,rdx
 jb named_at_scan
named_at_valid:
 SAVE 40
 mov r12,rdi
 mov r13,rsi
 mov r14,rdx
 xor edi,edi
 lea rsi,[r14+1]
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 cmp rax,-4095
 jae named_at_alloc_error
 mov r15,rax
 mov rdi,r15
 mov rsi,r13
 mov rcx,r14
 cld
 rep movsb
 mov byte ptr [rdi],0
 mov rdi,r12
 mov rsi,r15
 call check_named_body
 mov rbx,rax
 mov rdi,r15
 lea rsi,[r14+1]
 mov eax,11
 syscall
 test rax,rax
 jnz fatal_runtime
 mov rax,rbx
 jmp named_at_return
named_at_alloc_error:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
named_at_return:
 RESTORE 40

/* Exact Linux Rust1.95 ordinary executable initialization. This is a bound
 * composition entry for other ordinary executables, never a callable owner
 * entry. Closed standard FDs must be reserved before an owned file is opened.
 * Poll retries EINTR; EINVAL/EAGAIN/ENOMEM select the original fcntl fallback.
 * First missing FD opens /dev/null O_RDWR without CLOEXEC; later missing FDs
 * use dup of that first FD, falling back to another open if dup fails.
 */
.org 0x1c00
ordinary_init:
 SAVE 72
 mov r12,-1
 mov qword ptr [rsp],0
 mov qword ptr [rsp+8],1
 mov qword ptr [rsp+16],2
ordinary_poll:
 mov rdi,rsp
 mov esi,3
 xor edx,edx
 mov eax,7
 syscall
 test rax,rax
 jns ordinary_poll_scan
 cmp rax,-4
 je ordinary_poll
 cmp rax,-22
 je ordinary_fcntl_start
 cmp rax,-11
 je ordinary_fcntl_start
 cmp rax,-12
 je ordinary_fcntl_start
 jmp fatal_runtime
ordinary_poll_scan:
 xor ebp,ebp
ordinary_poll_next:
 test word ptr [rsp+rbp*8+6],0x20
 jz ordinary_poll_advance
 call ordinary_open_null
ordinary_poll_advance:
 inc ebp
 cmp ebp,3
 jb ordinary_poll_next
 jmp ordinary_sigpipe
ordinary_fcntl_start:
 xor ebp,ebp
ordinary_fcntl_next:
 mov edi,ebp
 mov esi,1
 mov eax,72
 syscall
 cmp rax,-9
 jne ordinary_fcntl_advance
 call ordinary_open_null
ordinary_fcntl_advance:
 inc ebp
 cmp ebp,3
 jb ordinary_fcntl_next
ordinary_sigpipe:
 mov qword ptr [rsp],1
 mov qword ptr [rsp+8],0
 mov qword ptr [rsp+16],0
 mov qword ptr [rsp+24],0
 mov edi,13
 mov rsi,rsp
 xor edx,edx
 mov r10d,8
 mov eax,13
 syscall
 test rax,rax
 jnz fatal_runtime
 xor eax,eax
 RESTORE 72
ordinary_open_null:
 cmp r12,-1
 je ordinary_null_open
 mov rdi,r12
 mov eax,32
 syscall
 test rax,rax
 jns ordinary_null_return
ordinary_null_open:
 mov edi,-100
 lea rsi,[rip+dev_null_path]
 mov edx,2
 xor r10d,r10d
 mov eax,257
 syscall
 test rax,rax
 js fatal_runtime
 mov r12,rax
ordinary_null_return:
 ret
dev_null_path:
 .asciz "/dev/null"

/* Rust1.95 BufReader<StdinRaw>::read with its original8192-byte capacity.
 * Inputs state,pos/filled/data(8208B), destination, requested bytes.
 * Bypass the buffer only when it is empty and request>=8192. No EINTR
 * retry here: the first logical1-byte read returns that error; read_exact
 * alone retries it. StdinRaw maps actual EBADF to successful EOF.
 */
.org 0x1e00
ordinary_stdin_read:
 mov r10,rdi
 mov r8,rsi
 mov r9,rdx
 mov rax,[r10]
 mov rcx,[r10+8]
 cmp rax,rcx
 jb ordinary_stdin_copy
 mov qword ptr [r10],0
 mov qword ptr [r10+8],0
 cmp rdx,8192
 jae ordinary_stdin_direct
 xor edi,edi
 lea rsi,[r10+16]
 mov edx,8192
 xor eax,eax
 syscall
 cmp rax,-9
 je ordinary_stdin_eof
 test rax,rax
 js ordinary_stdin_return
 mov [r10+8],rax
 mov rcx,rax
 xor eax,eax
ordinary_stdin_copy:
 sub rcx,rax
 cmp rcx,r9
 cmova rcx,r9
 lea rsi,[r10+rax+16]
 mov rdi,r8
 mov r9,rcx
 cld
 rep movsb
 add [r10],r9
 mov rax,r9
 ret
ordinary_stdin_direct:
 xor edi,edi
 xor eax,eax
 syscall
 cmp rax,-9
 jne ordinary_stdin_return
ordinary_stdin_eof:
 xor eax,eax
ordinary_stdin_return:
 ret
/* Last page is RW only; never executable. The image is loaded once per
 * process/module. Fork inherits the same current cache just as Rust does. */
.org 8192-232
statx_state:
 .byte 0
