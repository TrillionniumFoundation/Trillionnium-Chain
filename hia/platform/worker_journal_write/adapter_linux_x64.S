/* Native Worker atomic_write, including getrandom 0.4.2 GNU/Linux backend.
 * The dynamic imports are platform primitives; all journal decisions, path
 * construction, entropy caching and durable replacement remain here.
 * The separately placed RX/RW sections contain the exact qualified file ELF.
 */
.intel_syntax noprefix
.text
.set STDIOTAG,0x100000000
.set SEMANTICTAG,0x300000000
.set ABITAG,0x400000000
.set ALLOCTAG,0x500000000
.set ENTROPYOSTAG,0x700000000
.set ENTROPYINTERNALTAG,0x800000000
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

/* Actual libc entry initialization is needed by the GNU entropy provider.
 * Loading the callable shared image does not invoke this ordinary entry.
 */
.globl _start
.hidden _start
.type _start,@function
_start:
 xor ebp,ebp
 mov r9,rdx
 pop rsi
 mov rdx,rsp
 and rsp,-16
 push rax
 push rsp
 xor r8d,r8d
 xor ecx,ecx
 lea rdi,[rip+wjw_main]
 call __libc_start_main@PLT
 ud2
.size _start,.-_start

/* Transport request: (1,path_length,bytes_length,0), raw path, raw contents.
 * Response: (WJWRITE1,status,0,0). Each response is one flushed transaction.
 */
.type wjw_main,@function
wjw_main:
 SAVE 8472
 mov r12,rdi
 call wjw_file_init
 cmp r12,1
 jne wjw_normal_bad_initial
 xor r12d,r12d
 xor r13d,r13d
 lea rbx,[rsp+256]
 mov qword ptr [rbx],0
 mov qword ptr [rbx+8],0
wjw_normal_request:
 mov rdi,rbx
 mov rsi,rsp
 mov edx,1
 call wjw_file_stdin
 test rax,rax
 jz wjw_normal_success
 cmp rax,1
 jne wjw_normal_bad
 lea rsi,[rsp+1]
 mov edx,31
 call wjw_read_exact
 cmp eax,1
 jne wjw_normal_bad
 cmp qword ptr [rsp],1
 jne wjw_normal_bad
 cmp qword ptr [rsp+24],0
 jne wjw_normal_bad
 mov r14,[rsp+8]
 inc r14
 jz wjw_normal_resource
 test r14,r14
 js wjw_normal_resource
 xor edi,edi
 mov rsi,r14
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 cmp rax,-4095
 jae wjw_normal_resource
 mov r12,rax
 mov rsi,r12
 mov rdx,[rsp+8]
 call wjw_read_exact
 cmp eax,1
 jne wjw_normal_bad
 mov r15,[rsp+16]
 test r15,r15
 js wjw_normal_resource
 jnz wjw_normal_data_nonempty
 inc r15
wjw_normal_data_nonempty:
 xor edi,edi
 mov rsi,r15
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 cmp rax,-4095
 jae wjw_normal_resource
 mov r13,rax
 mov rsi,r13
 mov rdx,[rsp+16]
 call wjw_read_exact
 cmp eax,1
 jne wjw_normal_bad
 mov rdi,r12
 mov rsi,[rsp+8]
 mov rdx,r13
 mov rcx,[rsp+16]
 call trnm_worker_journal_atomic_write_v1
 mov [rsp+40],rax
 xor ebp,ebp
 call wjw_normal_unmap
 test eax,eax
 jnz wjw_normal_resource
 movabs rax,0x3145544952574a57
 mov [rsp+32],rax
 mov qword ptr [rsp+48],0
 mov qword ptr [rsp+56],0
 lea rsi,[rsp+32]
 mov edx,32
 call wjw_file_stdout
 test rax,rax
 jnz wjw_normal_resource
 jmp wjw_normal_request
wjw_normal_success:
 xor ebp,ebp
 jmp wjw_normal_exit
wjw_normal_bad_initial:
 xor r12d,r12d
 xor r13d,r13d
wjw_normal_bad:
 mov ebp,64
 jmp wjw_normal_exit
wjw_normal_resource:
 mov ebp,71
wjw_normal_exit:
 call wjw_normal_unmap
 test eax,eax
 jz wjw_normal_return
 mov ebp,71
wjw_normal_return:
 mov eax,ebp
 RESTORE 8472
.size wjw_main,.-wjw_main

/* Normal-only helpers preserve all live mapping registers. */
wjw_normal_unmap:
 push rbp
 xor ebp,ebp
 test r13,r13
 jz wjw_normal_unmap_path
 mov rdi,r13
 mov rsi,r15
 mov eax,11
 syscall
 test rax,rax
 jz wjw_normal_unmap_data_ok
 mov ebp,1
wjw_normal_unmap_data_ok:
 xor r13d,r13d
wjw_normal_unmap_path:
 test r12,r12
 jz wjw_normal_unmap_done
 mov rdi,r12
 mov rsi,r14
 mov eax,11
 syscall
 test rax,rax
 jz wjw_normal_unmap_path_ok
 mov ebp,1
wjw_normal_unmap_path_ok:
 xor r12d,r12d
wjw_normal_unmap_done:
 mov eax,ebp
 pop rbp
 ret
wjw_read_exact:
 push r12
 push r13
 push r14
 mov r12,rsi
 mov r13,rdx
wjw_read_exact_loop:
 test r13,r13
 jz wjw_read_exact_ok
 mov rdi,rbx
 mov rsi,r12
 mov rdx,r13
 call wjw_file_stdin
 cmp rax,-4
 je wjw_read_exact_loop
 test rax,rax
 jle wjw_read_exact_bad
 add r12,rax
 sub r13,rax
 jmp wjw_read_exact_loop
wjw_read_exact_ok:
 mov eax,1
 jmp wjw_read_exact_return
wjw_read_exact_bad:
 xor eax,eax
wjw_read_exact_return:
 pop r14
 pop r13
 pop r12
 ret

/* uint64_t atomic_write(path,path_length,bytes,bytes_length).
 * Borrowed spans must remain live and unmodified through this call. Allocation
 * is private; no caller buffer is retained and no result mapping is published.
 */
.globl trnm_worker_journal_atomic_write_v1
.type trnm_worker_journal_atomic_write_v1,@function
trnm_worker_journal_atomic_write_v1:
 test rsi,rsi
 js wjw_abi_error
 test rcx,rcx
 js wjw_abi_error
 test rsi,rsi
 jz wjw_atomic_path_valid
 test rdi,rdi
 jz wjw_abi_error
wjw_atomic_path_valid:
 test rcx,rcx
 jz wjw_atomic_data_valid
 test rdx,rdx
 jz wjw_abi_error
wjw_atomic_data_valid:
 SAVE 120
 mov r12,rdi
 mov r13,rsi
 mov r14,rdx
 mov r15,rcx
 xor ebp,ebp
 mov rbx,-1
 mov rdx,rsp
 call wjw_path_parts
 test eax,eax
 jz wjw_atomic_filename
 lea rdi,[rsp+32]
 call wjw_entropy_fill16
 test rax,rax
 jnz wjw_atomic_return
 /* Preserve the original order: filename, entropy, path construction, then
  * CString/NUL validation in the temporary OpenOptions::open call. */
 mov rcx,[rsp+16]
 cmp qword ptr [rsp+24],0
 je wjw_atomic_parent_length
 mov ecx,1
wjw_atomic_parent_length:
 mov [rsp+96],rcx
 mov rax,r13
 add rax,rcx
 jc wjw_atomic_capacity
 add rax,rcx
 jc wjw_atomic_capacity
 add rax,[rsp+8]
 jc wjw_atomic_capacity
 add rax,43
 jc wjw_atomic_capacity
 test rax,rax
 js wjw_atomic_capacity
 mov [rsp+48],rax
 xor edi,edi
 mov rsi,rax
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 cmp rax,-4095
 jae wjw_atomic_alloc_errno
 mov rbp,rax
 mov [rsp+88],rax
 mov rdi,rbp
 mov rsi,r12
 mov rcx,r13
 cld
 rep movsb
 mov byte ptr [rdi],0
 inc rdi
 mov [rsp+56],rdi
 cmp qword ptr [rsp+24],0
 je wjw_atomic_parent_copy
 mov byte ptr [rdi],46
 inc rdi
 jmp wjw_atomic_parent_copied
wjw_atomic_parent_copy:
 mov rsi,r12
 mov rcx,[rsp+16]
 rep movsb
wjw_atomic_parent_copied:
 mov byte ptr [rdi],0
 inc rdi
 mov [rsp+64],rdi
 mov rsi,[rsp+56]
 mov rcx,[rsp+96]
 rep movsb
 cmp byte ptr [rdi-1],47
 je wjw_atomic_joined_parent
 mov byte ptr [rdi],47
 inc rdi
wjw_atomic_joined_parent:
 mov byte ptr [rdi],46
 inc rdi
 mov rsi,r12
 add rsi,[rsp]
 mov rcx,[rsp+8]
 rep movsb
 mov byte ptr [rdi],46
 inc rdi
 lea rsi,[rsp+32]
 lea rdx,[rip+wjw_hex]
 mov ecx,16
wjw_atomic_hex_loop:
 movzx eax,byte ptr [rsi]
 mov r8d,eax
 shr eax,4
 mov al,byte ptr [rdx+rax]
 stosb
 mov eax,r8d
 and eax,15
 mov al,byte ptr [rdx+rax]
 stosb
 inc rsi
 dec ecx
 jnz wjw_atomic_hex_loop
 mov dword ptr [rdi],0x706d742e
 add rdi,4
 mov byte ptr [rdi],0
 sub rdi,[rsp+64]
 mov [rsp+72],rdi
 mov rsi,[rsp+64]
 mov rcx,rdi
wjw_atomic_nul_scan:
 cmp byte ptr [rsi],0
 je wjw_atomic_nul
 inc rsi
 dec rcx
 jnz wjw_atomic_nul_scan
wjw_atomic_open:
 mov edi,-100
 mov rsi,[rsp+64]
 mov edx,0xa00c1
 mov r10d,384
 mov eax,257
 syscall
 cmp rax,-4
 je wjw_atomic_open
 test rax,rax
 js wjw_atomic_stdio_without_file
 mov rbx,rax
wjw_atomic_write_loop:
 test r15,r15
 jz wjw_atomic_sync
 mov rdi,rbx
 mov rsi,r14
 mov rdx,r15
 mov eax,1
 syscall
 cmp rax,-4
 je wjw_atomic_write_loop
 test rax,rax
 js wjw_atomic_stdio_with_file
 jz wjw_atomic_write_zero
 add r14,rax
 sub r15,rax
 jmp wjw_atomic_write_loop
wjw_atomic_sync:
 mov rdi,rbx
 call wjw_sync_all
 test rax,rax
 js wjw_atomic_stdio_with_file
 mov rdi,[rsp+64]
 mov rsi,rbx
 call wjw_check_named_fd
 test rax,rax
 jnz wjw_atomic_cleanup_error
 mov rdi,[rsp+64]
 mov rsi,[rsp+88]
 mov eax,82
 syscall
 test rax,rax
 js wjw_atomic_stdio_with_file
 mov rdi,[rsp+88]
 mov rsi,rbx
 call wjw_check_named_fd
 test rax,rax
 jnz wjw_atomic_cleanup_error
wjw_atomic_parent_open:
 mov edi,-100
 mov rsi,[rsp+56]
 mov edx,0x80000
 mov r10d,438
 mov eax,257
 syscall
 cmp rax,-4
 je wjw_atomic_parent_open
 test rax,rax
 js wjw_atomic_stdio_with_file
 mov [rsp+104],rax
 mov rdi,rax
 call wjw_sync_all
 mov [rsp+80],rax
 mov rdi,[rsp+104]
 call wjw_file_close
 mov rax,[rsp+80]
 test rax,rax
 js wjw_atomic_stdio_with_file
 xor eax,eax
 jmp wjw_atomic_drop_file
wjw_atomic_write_zero:
 movabs rax,SEMANTICTAG+12
 jmp wjw_atomic_cleanup_error
wjw_atomic_stdio_with_file:
 neg rax
 movabs rdx,STDIOTAG
 or rax,rdx
wjw_atomic_cleanup_error:
 mov [rsp+80],rax
 mov rdi,[rsp+64]
 mov eax,87
 syscall
 mov rax,[rsp+80]
wjw_atomic_drop_file:
 mov [rsp+80],rax
 mov rdi,rbx
 call wjw_file_close
 mov rax,[rsp+80]
 jmp wjw_atomic_unmap
wjw_atomic_stdio_without_file:
 neg rax
 movabs rdx,STDIOTAG
 or rax,rdx
 jmp wjw_atomic_unmap
wjw_atomic_nul:
 movabs rax,SEMANTICTAG+6
wjw_atomic_unmap:
 mov [rsp+80],rax
 mov rdi,rbp
 mov rsi,[rsp+48]
 mov eax,11
 syscall
 test rax,rax
 jnz wjw_abort
 mov rax,[rsp+80]
 jmp wjw_atomic_return
wjw_atomic_alloc_errno:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
 jmp wjw_atomic_return
wjw_atomic_capacity:
 movabs rax,ALLOCTAG+12
 jmp wjw_atomic_return
wjw_atomic_filename:
 movabs rax,SEMANTICTAG+11
wjw_atomic_return:
 RESTORE 120
.size trnm_worker_journal_atomic_write_v1,.-trnm_worker_journal_atomic_write_v1
wjw_abi_error:
 movabs rax,ABITAG
 ret

wjw_sync_all:
 mov eax,74
 syscall
 cmp rax,-4
 je wjw_sync_all
 ret

/* Same original ordering as check_named_file, without inventing an open_regular
 * owner for the deliberately write-only, create_new temporary descriptor. */
wjw_check_named_fd:
 SAVE 296
 mov r12,rdi
 mov r13,rsi
 mov edi,-100
 mov rsi,r12
 mov edx,0x100
 mov rcx,rsp
 call wjw_file_metadata
 test rax,rax
 js wjw_named_errno
 mov rdi,r13
 lea rsi,[rip+wjw_empty]
 mov edx,0x1000
 lea rcx,[rsp+144]
 call wjw_file_metadata
 test rax,rax
 js wjw_named_errno
 mov eax,dword ptr [rsp+24]
 and eax,0xf000
 cmp eax,0x8000
 jne wjw_named_not_regular
 mov rax,[rsp]
 cmp rax,[rsp+144]
 jne wjw_named_replaced
 mov rax,[rsp+8]
 cmp rax,[rsp+152]
 jne wjw_named_replaced
 xor eax,eax
 jmp wjw_named_return
wjw_named_errno:
 neg rax
 movabs rdx,STDIOTAG
 or rax,rdx
 jmp wjw_named_return
wjw_named_not_regular:
 movabs rax,SEMANTICTAG+3
 jmp wjw_named_return
wjw_named_replaced:
 movabs rax,SEMANTICTAG+4
wjw_named_return:
 RESTORE 296

/* Rust Path::file_name + the helper's nonempty-parent-or-dot selection.
 * Reviewed from the 2717-case actual Rust 1.95 prototype. Only ASCII slash and
 * non-leading dot components normalize; .. and all other raw bytes remain.
 * Output words: basename start, basename bytes, parent prefix bytes, use dot.
 * Missing filename returns zero and does not write the output.
 */
wjw_path_parts:
 test rsi,rsi
 jz wjw_no_filename
 xor r8d,r8d
 cmp byte ptr [rdi],47
 sete r8b
 mov rax,rsi
 call wjw_trim_back
 cmp rax,r8
 jbe wjw_no_filename
 mov r10,rax
 mov rcx,rax
wjw_find_start:
 cmp rcx,r8
 jbe wjw_found_start
 cmp byte ptr [rdi+rcx-1],47
 je wjw_found_start
 dec rcx
 jmp wjw_find_start
wjw_found_start:
 mov r9,r10
 sub r9,rcx
 cmp r9,1
 jne wjw_maybe_parent
 cmp byte ptr [rdi+rcx],46
 je wjw_no_filename
 jmp wjw_path_named
wjw_maybe_parent:
 cmp r9,2
 jne wjw_path_named
 cmp word ptr [rdi+rcx],0x2e2e
 je wjw_no_filename
wjw_path_named:
 mov r11,rcx
 mov rax,rcx
 call wjw_trim_back
 mov [rdx],r11
 sub r10,r11
 mov [rdx+8],r10
 mov [rdx+16],rax
 test rax,rax
 sete cl
 movzx ecx,cl
 mov [rdx+24],rcx
 mov eax,1
 ret
wjw_no_filename:
 xor eax,eax
 ret
wjw_trim_back:
 cmp rax,r8
 jbe wjw_trim_done
 cmp byte ptr [rdi+rax-1],47
 je wjw_trim_one
 cmp byte ptr [rdi+rax-1],46
 jne wjw_trim_done
 cmp rax,1
 je wjw_trim_done
 cmp byte ptr [rdi+rax-2],47
 jne wjw_trim_done
wjw_trim_one:
 dec rax
 jmp wjw_trim_back
wjw_trim_done:
 ret

/* getrandom 0.4.2, linux_android_with_fallback on x86_64 GNU/Linux.
 * LazyPtr publishes only its pointer using intentionally relaxed, unsynchronized
 * load/store. Cold callers may race, probe more than once, and overwrite state.
 */
wjw_entropy_fill16:
 SAVE 24
 mov r12,rdi
 mov r13d,16
 mov r14,[rip+wjw_getrandom_fn]
 test r14,r14
 jnz wjw_entropy_selected
 xor edi,edi
 lea rsi,[rip+wjw_getrandom_name]
 call dlsym@PLT
 mov r14,rax
 test r14,r14
 jz wjw_entropy_not_available
 mov edi,1
 xor esi,esi
 xor edx,edx
 call r14
 test rax,rax
 jns wjw_entropy_cache
 call __errno_location@PLT
 cmp dword ptr [rax],38
 je wjw_entropy_not_available
 cmp dword ptr [rax],1
 jne wjw_entropy_cache
wjw_entropy_not_available:
 mov r14,-1
wjw_entropy_cache:
 mov [rip+wjw_getrandom_fn],r14
wjw_entropy_selected:
 cmp r14,-1
 je wjw_entropy_file_select
wjw_entropy_getrandom_loop:
 mov rdi,r12
 mov rsi,r13
 xor edx,edx
 call r14
 test rax,rax
 jg wjw_entropy_getrandom_progress
 cmp rax,-1
 jne wjw_entropy_unexpected
 call wjw_entropy_errno
 movabs rdx,ENTROPYOSTAG+4
 cmp rax,rdx
 je wjw_entropy_getrandom_loop
 jmp wjw_entropy_return
wjw_entropy_getrandom_progress:
 cmp rax,r13
 ja wjw_entropy_unexpected
 add r12,rax
 sub r13,rax
 jnz wjw_entropy_getrandom_loop
 xor eax,eax
 jmp wjw_entropy_return
wjw_entropy_file_select:
 mov rdi,r12
 mov rsi,r13
 call wjw_entropy_file
 jmp wjw_entropy_return
wjw_entropy_unexpected:
 movabs rax,ENTROPYINTERNALTAG+65538
wjw_entropy_return:
 RESTORE 24

/* Encode getrandom::Error exactly: nonpositive errno is the internal error,
 * never an invented positive errno. Callers implement EINTR retry explicitly.
 */
wjw_entropy_errno:
 sub rsp,8
 call __errno_location@PLT
 mov eax,dword ptr [rax]
 add rsp,8
 test eax,eax
 jle wjw_entropy_nonpositive
 movabs rdx,ENTROPYOSTAG
 or rax,rdx
 ret
wjw_entropy_nonpositive:
 movabs rax,ENTROPYINTERNALTAG+65537
 ret

/* The cached file FD has the original acquire/release protocol. Successful
 * initialization keeps its O_CLOEXEC /dev/urandom FD for this image's lifetime.
 * Failure stores -1, wakes waiters and permits a later fresh initialization.
 */
wjw_entropy_file:
 SAVE 24
 mov r12,rdi
 mov r13,rsi
wjw_entropy_file_state:
 mov eax,dword ptr [rip+wjw_random_fd]
 cmp eax,-1
 je wjw_entropy_file_cas
 cmp eax,-2
 je wjw_entropy_file_wait
 mov r14d,eax
 jmp wjw_entropy_file_read
wjw_entropy_file_cas:
 mov edx,-2
 lock cmpxchg dword ptr [rip+wjw_random_fd],edx
 jne wjw_entropy_file_state
 call wjw_entropy_open_fd
 mov r15,rax
 cmp rax,0x7fffffff
 ja wjw_entropy_file_init_error
 mov dword ptr [rip+wjw_random_fd],eax
 mov r14d,eax
 jmp wjw_entropy_file_wake
wjw_entropy_file_init_error:
 mov dword ptr [rip+wjw_random_fd],-1
wjw_entropy_file_wake:
 mov edi,202
 lea rsi,[rip+wjw_random_fd]
 mov edx,129
 mov ecx,0x7fffffff
 xor r8d,r8d
 xor r9d,r9d
 xor eax,eax
 call syscall@PLT
 test rax,rax
 js wjw_abort
 cmp r15,0x7fffffff
 ja wjw_entropy_file_error_return
 jmp wjw_entropy_file_read
wjw_entropy_file_wait:
 mov edi,202
 lea rsi,[rip+wjw_random_fd]
 mov edx,128
 mov ecx,-2
 xor r8d,r8d
 xor r9d,r9d
 xor eax,eax
 call syscall@PLT
 test rax,rax
 jz wjw_entropy_file_state
 cmp rax,-1
 jne wjw_abort
 call __errno_location@PLT
 cmp dword ptr [rax],11
 jne wjw_abort
 jmp wjw_entropy_file_state
wjw_entropy_file_read:
 mov edi,r14d
 mov rsi,r12
 mov rdx,r13
 call read@PLT
 test rax,rax
 jg wjw_entropy_file_progress
 cmp rax,-1
 jne wjw_entropy_file_unexpected
 call wjw_entropy_errno
 movabs rdx,ENTROPYOSTAG+4
 cmp rax,rdx
 je wjw_entropy_file_read
 jmp wjw_entropy_file_return
wjw_entropy_file_progress:
 cmp rax,r13
 ja wjw_entropy_file_unexpected
 add r12,rax
 sub r13,rax
 jnz wjw_entropy_file_read
 xor eax,eax
 jmp wjw_entropy_file_return
wjw_entropy_file_error_return:
 mov rax,r15
 jmp wjw_entropy_file_return
wjw_entropy_file_unexpected:
 movabs rax,ENTROPYINTERNALTAG+65538
wjw_entropy_file_return:
 RESTORE 24

/* Open /dev/random, wait until ready, close it, then open /dev/urandom.
 * open and poll retry Interrupted; close suppresses errors without retry.
 */
wjw_entropy_open_fd:
 SAVE 24
 lea rdi,[rip+wjw_dev_random]
 call wjw_entropy_open_readonly
 cmp rax,0x7fffffff
 ja wjw_entropy_open_fd_return
 mov r12d,eax
 mov dword ptr [rsp],eax
 mov word ptr [rsp+4],1
 mov word ptr [rsp+6],0
wjw_entropy_poll:
 mov rdi,rsp
 mov esi,1
 mov edx,-1
 call poll@PLT
 test eax,eax
 jns wjw_entropy_poll_success
 call wjw_entropy_errno
 movabs rdx,ENTROPYOSTAG+4
 cmp rax,rdx
 je wjw_entropy_poll
 mov r13,rax
 jmp wjw_entropy_poll_close
wjw_entropy_poll_success:
 cmp eax,1
 jne wjw_abort
 xor r13d,r13d
wjw_entropy_poll_close:
 mov edi,r12d
 call close@PLT
 test r13,r13
 jnz wjw_entropy_poll_error
 lea rdi,[rip+wjw_dev_urandom]
 call wjw_entropy_open_readonly
 jmp wjw_entropy_open_fd_return
wjw_entropy_poll_error:
 mov rax,r13
wjw_entropy_open_fd_return:
 RESTORE 24
wjw_entropy_open_readonly:
 push r12
 mov r12,rdi
wjw_entropy_open_retry:
 mov rdi,r12
 mov esi,0x80000
 xor edx,edx
 xor eax,eax
 call open@PLT
 test eax,eax
 jns wjw_entropy_open_ok
 call wjw_entropy_errno
 movabs rdx,ENTROPYOSTAG+4
 cmp rax,rdx
 je wjw_entropy_open_retry
 pop r12
 ret
wjw_entropy_open_ok:
 mov eax,eax
 pop r12
 ret
wjw_abort:
 and rsp,-16
 call abort@PLT
 ud2

.section .rodata
wjw_hex: .ascii "0123456789abcdef"
wjw_empty: .byte 0
wjw_getrandom_name: .asciz "getrandom"
wjw_dev_random: .asciz "/dev/random"
wjw_dev_urandom: .asciz "/dev/urandom"
.section .data
.balign 8
wjw_getrandom_fn: .quad 0
wjw_random_fd: .long -1

/* The linker script enforces the qualified image's exact relative RX/RW
 * placement. No loaded page is both writable and executable. */
.section .wjf_rx,"ax",@progbits
.balign 4096
.globl wjw_file_image
.hidden wjw_file_image
wjw_file_image:
 .incbin "worker_journal_file.rx"
.set wjw_file_metadata,wjw_file_image+5608
.set wjw_file_stdout,wjw_file_image+6120
.set wjw_file_close,wjw_file_image+6632
.set wjw_file_init,wjw_file_image+7400
.set wjw_file_stdin,wjw_file_image+7912
.section .wjf_rw,"aw",@progbits
.balign 4096
.globl wjw_file_state
.hidden wjw_file_state
wjw_file_state:
 .zero 4096
.section .note.GNU-stack,"",@progbits
