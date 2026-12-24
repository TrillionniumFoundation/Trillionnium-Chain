/* Complete retained try_lock_path and lock_snapshot, Linux x86-64.
 * Embed the qualified file image unchanged. Directory-follow metadata shares
 * that image's actual statx cache, with a distinct flags-zero fallback.
 */
.intel_syntax noprefix
.text
.globl _start
.set STDIOTAG,0x100000000
.set SEMANTICTAG,0x300000000
.set ABITAG,0x400000000
.set ALLOCTAG,0x500000000
.set FILE_OPEN,1768
.set FILE_TRY,2792
.set FILE_LOCK,3304
.set FILE_CHECK,4072
.set FILE_SNAPSHOT,4840
.set FILE_RELEASE,5096
.set FILE_METADATA,5608
.set FILE_STDOUT,6120
.set FILE_INIT,7400
.set FILE_STDIN,7912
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

/* Request: command,0,0,path_length. Commands1/2 construct,3 observes,4 drops.
 * Response128: WJLOCK01,status,acquired,owner_present,12 observation words.
 */
_start:
 call file_image+FILE_INIT
 xor r12d,r12d
 xor r15d,r15d
 cmp qword ptr [rsp],1
 jne protocol_failure
 sub rsp,8704
 lea rbx,[rsp+256]
 mov qword ptr [rbx],0
 mov qword ptr [rbx+8],0
normal_request:
 mov rdi,rbx
 mov rsi,rsp
 mov edx,1
 call file_image+FILE_STDIN
 test rax,rax
 jz normal_eof
 cmp rax,1
 jne protocol_failure
 lea rsi,[rsp+1]
 mov edx,31
 call read_exact
 cmp eax,1
 jne protocol_failure
 cmp qword ptr [rsp+8],0
 jne protocol_failure
 cmp qword ptr [rsp+16],0
 jne protocol_failure
 mov qword ptr [rsp+48],-1
 cmp qword ptr [rsp],1
 je normal_path
 cmp qword ptr [rsp],2
 je normal_path
 cmp qword ptr [rsp+24],0
 jne protocol_failure
 test r12,r12
 jz protocol_failure
 cmp qword ptr [rsp],3
 je normal_observe
 cmp qword ptr [rsp],4
 jne protocol_failure
 mov rdi,r12
 call wjl_release
 test rax,rax
 jnz normal_publish
 xor r12d,r12d
 jmp normal_publish
normal_observe:
 xor eax,eax
 jmp normal_publish
normal_path:
 test r12,r12
 jnz protocol_failure
 mov r14,[rsp+24]
 mov rsi,r14
 inc rsi
 jz execution_failure
 test rsi,rsi
 js execution_failure
 mov [rsp+224],rsi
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
 mov qword ptr [rsp+216],0
 mov rdi,r15
 mov rsi,r14
 lea rdx,[rsp+216]
 cmp qword ptr [rsp],2
 je normal_snapshot_lock
 lea rcx,[rsp+48]
 call wjl_try_lock_path
 jmp normal_constructed
normal_snapshot_lock:
 call wjl_lock_snapshot
normal_constructed:
 mov [rsp+40],rax
 test rax,rax
 jnz normal_path_done
 mov r12,[rsp+216]
normal_path_done:
 mov rdi,r15
 mov rsi,[rsp+224]
 mov eax,11
 syscall
 xor r15d,r15d
 test rax,rax
 jnz execution_failure
 mov rax,[rsp+40]
normal_publish:
 movabs rdx,0x31304b434f4c4a57
 mov [rsp+32],rdx
 mov [rsp+40],rax
 xor eax,eax
 test r12,r12
 setnz al
 mov [rsp+56],rax
 lea rdi,[rsp+64]
 xor eax,eax
 mov ecx,12
 cld
 rep stosq
 test r12,r12
 jz normal_write
 mov rdi,r12
 lea rsi,[rsp+64]
 call wjl_snapshot
 test rax,rax
 jnz execution_failure
normal_write:
 lea rsi,[rsp+32]
 mov edx,128
 call file_image+FILE_STDOUT
 test rax,rax
 jnz execution_failure
 jmp normal_request
normal_eof:
 xor edi,edi
 jmp normal_cleanup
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
 call file_image+FILE_STDIN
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
 jmp normal_cleanup
execution_failure:
 mov edi,71
normal_cleanup:
 mov ebp,edi
 and rsp,-16
 test r12,r12
 jz normal_transport_cleanup
 mov rdi,r12
 call wjl_release
 test rax,rax
 jz normal_transport_cleanup
 mov ebp,71
normal_transport_cleanup:
 test r15,r15
 jz normal_exit
 mov rdi,r15
 mov rsi,[rsp+224]
 mov eax,11
 syscall
normal_exit:
 mov edi,ebp
 mov eax,60
 syscall

/* (raw_path,len,out_file,out_acquired) -> status. */
.org 0x800
wjl_try_lock_path:
 test rdx,rdx
 jz abi_error
 test rcx,rcx
 jz abi_error
 test rsi,rsi
 js abi_error
 jz try_valid
 test rdi,rdi
 jz abi_error
try_valid:
 SAVE 40
 mov r12,rdi
 mov r13,rsi
 mov r14,rdx
 mov r15,rcx
 call wjl_parent_length
 test rcx,rcx
 jz try_dot
 test rax,rax
 jz try_dot
 mov rdi,r12
 mov rsi,rax
 jmp try_dirs
try_dot:
 lea rdi,[rip+dot_path]
 mov esi,1
try_dirs:
 call wjl_create_dirs
 test rax,rax
 jnz try_return
 mov rdi,r12
 mov rsi,r13
 mov edx,1
 mov ecx,1
 lea r8,[rsp]
 call file_image+FILE_OPEN
 test rax,rax
 jnz try_return
 mov rdi,[rsp]
 mov esi,1
 lea rdx,[rsp+8]
 call file_image+FILE_TRY
 test rax,rax
 jnz try_drop_error
 cmp qword ptr [rsp+8],0
 je try_busy
 mov rdi,[rsp]
 call file_image+FILE_CHECK
 test rax,rax
 jnz try_drop_error
 mov rdx,[rsp]
 mov [r14],rdx
 mov qword ptr [r15],1
 jmp try_return
try_busy:
 mov rdi,[rsp]
 call file_image+FILE_RELEASE
 mov qword ptr [r15],0
 xor eax,eax
 jmp try_return
try_drop_error:
 mov rbp,rax
 mov rdi,[rsp]
 call file_image+FILE_RELEASE
 mov rax,rbp
try_return:
 RESTORE 40

/* (raw_path,len,out_file) -> status. Filename refusal precedes all I/O. */
.org 0xb00
wjl_lock_snapshot:
 test rdx,rdx
 jz abi_error
 test rsi,rsi
 js abi_error
 jz lock_valid
 test rdi,rdi
 jz abi_error
lock_valid:
 SAVE 104
 mov r12,rdi
 mov r13,rsi
 mov r14,rdx
 lea rdx,[rsp]
 call wjl_path_parts
 test rax,rax
 jz lock_no_filename
 mov rdi,r12
 mov rsi,[rsp+16]
 cmp qword ptr [rsp+24],0
 je lock_parent_ready
 lea rdi,[rip+dot_path]
 mov esi,1
lock_parent_ready:
 mov [rsp+32],rdi
 mov [rsp+40],rsi
 mov rax,rsi
 xor ecx,ecx
 cmp byte ptr [rdi+rsi-1],47
 setne cl
 mov [rsp+48],rcx
 add rax,rcx
 jc lock_capacity
 add rax,[rsp+8]
 jc lock_capacity
 add rax,16
 jc lock_capacity
 test rax,rax
 js lock_capacity
 mov rbp,rax
 xor edi,edi
 mov rsi,rbp
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 cmp rax,-4095
 jae lock_alloc_errno
 mov r15,rax
 mov rdi,r15
 mov rsi,[rsp+32]
 mov rcx,[rsp+40]
 cld
 rep movsb
 cmp qword ptr [rsp+48],0
 je lock_join_leaf
 mov byte ptr [rdi],47
 inc rdi
lock_join_leaf:
 mov byte ptr [rdi],46
 inc rdi
 mov rsi,r12
 add rsi,[rsp]
 mov rcx,[rsp+8]
 rep movsb
 lea rsi,[rip+snapshot_suffix]
 mov ecx,15
 rep movsb
 mov rdi,[rsp+32]
 mov rsi,[rsp+40]
 call wjl_create_dirs
 test rax,rax
 jnz lock_free_path
 mov rdi,r15
 lea rsi,[rbp-1]
 mov edx,1
 mov ecx,1
 lea r8,[rsp+56]
 call file_image+FILE_OPEN
 test rax,rax
 jnz lock_free_path
 mov rdi,[rsp+56]
 mov esi,1
 call file_image+FILE_LOCK
 test rax,rax
 jnz lock_drop_error
 mov rdi,[rsp+56]
 call file_image+FILE_CHECK
 test rax,rax
 jnz lock_drop_error
 mov rdx,[rsp+56]
 mov [r14],rdx
 jmp lock_free_path
lock_drop_error:
 mov rbx,rax
 mov rdi,[rsp+56]
 call file_image+FILE_RELEASE
 mov rax,rbx
lock_free_path:
 mov rbx,rax
 mov rdi,r15
 mov rsi,rbp
 mov eax,11
 syscall
 mov rax,rbx
 jmp lock_return
lock_no_filename:
 movabs rax,SEMANTICTAG+11
 jmp lock_return
lock_capacity:
 mov rax,-12
lock_alloc_errno:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
lock_return:
 RESTORE 104

/* Observation only: actual descriptor metadata, with no policy authority. */
.org 0x1000
wjl_snapshot:
 test rsi,rsi
 jz abi_error
 push r12
 sub rsp,272
 mov r12,rsi
 mov rsi,rsp
 call file_image+FILE_SNAPSHOT
 test rax,rax
 jnz snapshot_return
 mov rdi,[rsp+16]
 lea rsi,[rip+dot_path+1]
 mov edx,0x1000
 lea rcx,[rsp+128]
 call file_image+FILE_METADATA
 test rax,rax
 jns snapshot_metadata
 neg rax
 movabs rdx,STDIOTAG
 or rax,rdx
 jmp snapshot_return
snapshot_metadata:
 movabs rdx,0x314b434f4c4a5754
 mov [r12],rdx
 mov rdx,[rsp+16]
 mov [r12+8],rdx
 mov rdx,[rsp+24]
 mov [r12+16],rdx
 mov rdx,[rsp+128]
 mov [r12+24],rdx
 mov rdx,[rsp+136]
 mov [r12+32],rdx
 mov edx,[rsp+152]
 mov [r12+40],rdx
 mov rdx,[rsp+144]
 mov [r12+48],rdx
 mov edx,[rsp+156]
 mov [r12+56],rdx
 mov rdx,[rsp+176]
 mov [r12+64],rdx
 mov rdx,[rsp+32]
 mov [r12+72],rdx
 mov rdx,[rsp+40]
 mov [r12+80],rdx
 mov rdx,[rsp+48]
 mov [r12+88],rdx
snapshot_return:
 add rsp,272
 pop r12
 ret
.org 0x1100
wjl_release:
 jmp file_image+FILE_RELEASE

/* Raw Path::parent: rax=remaining prefix bytes, rcx=Some flag.
 * Unlike file_name, CurDir and ParentDir are valid removed components.
 */
.org 0x1200
wjl_parent_length:
 xor r8d,r8d
 test rsi,rsi
 jz parent_none
 cmp byte ptr [rdi],47
 sete r8b
 mov rax,rsi
 call wjl_trim_back
 cmp rax,r8
 jbe parent_none
parent_find:
 cmp rax,r8
 jbe parent_found
 cmp byte ptr [rdi+rax-1],47
 je parent_found
 dec rax
 jmp parent_find
parent_found:
 call wjl_trim_back
 mov ecx,1
 ret
parent_none:
 xor eax,eax
 xor ecx,ecx
 ret

/* Exact writer raw Path parser, renamed locally; no writer invocation. */
.org 0x1300
wjl_path_parts:
 test rsi,rsi
 jz wjl_no_filename
 xor r8d,r8d
 cmp byte ptr [rdi],47
 sete r8b
 mov rax,rsi
 call wjl_trim_back
 cmp rax,r8
 jbe wjl_no_filename
 mov r10,rax
 mov rcx,rax
wjl_find_start:
 cmp rcx,r8
 jbe wjl_found_start
 cmp byte ptr [rdi+rcx-1],47
 je wjl_found_start
 dec rcx
 jmp wjl_find_start
wjl_found_start:
 mov r9,r10
 sub r9,rcx
 cmp r9,1
 jne wjl_maybe_parent
 cmp byte ptr [rdi+rcx],46
 je wjl_no_filename
 jmp wjl_path_named
wjl_maybe_parent:
 cmp r9,2
 jne wjl_path_named
 cmp word ptr [rdi+rcx],0x2e2e
 je wjl_no_filename
wjl_path_named:
 mov r11,rcx
 mov rax,rcx
 call wjl_trim_back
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
wjl_no_filename:
 xor eax,eax
 ret
wjl_trim_back:
 cmp rax,r8
 jbe wjl_trim_done
 cmp byte ptr [rdi+rax-1],47
 je wjl_trim_one
 cmp byte ptr [rdi+rax-1],46
 jne wjl_trim_done
 cmp rax,1
 je wjl_trim_done
 cmp byte ptr [rdi+rax-2],47
 jne wjl_trim_done
wjl_trim_one:
 dec rax
 jmp wjl_trim_back
wjl_trim_done:
 ret

/* Rust1.95 DirBuilder::create_dir_all. Two passes, real mode0777 mkdir.
 * Only EEXIST consults following metadata. Its failure preserves EEXIST.
 */
.org 0x1500
wjl_create_dirs:
 SAVE 88
 mov r12,rdi
 mov r13,rsi
 mov qword ptr [rsp+24],0
 test rsi,rsi
 jz dirs_ok_unmapped
 call wjl_parent_length
 test rcx,rcx
 jz dirs_ok_unmapped
 mov rsi,r13
 inc rsi
 jz dirs_capacity
 test rsi,rsi
 js dirs_capacity
 xor edi,edi
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 cmp rax,-4095
 jae dirs_alloc_errno_unmapped
 mov r15,rax
 mov rdi,rax
 mov rsi,r12
 mov rcx,r13
 cld
 rep movsb
 mov byte ptr [rdi],0
 mov rdi,r15
 mov rcx,r13
 xor eax,eax
 repne scasb
 je dirs_nul
 xor ebx,ebx
 mov rbp,r13
dirs_descend:
 test rbp,rbp
 jz dirs_collect
 mov rdi,r15
 mov rsi,rbp
 call wjl_parent_length
 test rcx,rcx
 jz dirs_collect
 mov [rsp],rax
 movzx eax,byte ptr [r15+rbp]
 mov [rsp+8],rax
 mov byte ptr [r15+rbp],0
 mov rdi,r15
 mov esi,0x1ff
 mov eax,83
 syscall
 test rax,rax
 jns dirs_stop_descent
 cmp rax,-2
 je dirs_missing
 cmp rax,-17
 jne dirs_io_error
 mov rdi,r15
 call wjl_is_dir_follow
 test rax,rax
 jz dirs_exists_error
dirs_stop_descent:
 mov rax,[rsp+8]
 mov [r15+rbp],al
 jmp dirs_collect
dirs_missing:
 inc rbx
 mov rax,[rsp+8]
 mov [r15+rbp],al
 mov rbp,[rsp]
 jmp dirs_descend
dirs_collect:
 test rbx,rbx
 jz dirs_ok
 movabs rax,0x0fffffffffffffff
 cmp rbx,rax
 ja dirs_array_capacity
 mov rsi,rbx
 shl rsi,3
 mov [rsp+16],rsi
 xor edi,edi
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 cmp rax,-4095
 jae dirs_alloc_errno
 mov [rsp+24],rax
 mov r14,rax
 mov rbp,r13
 xor r12d,r12d
dirs_record:
 mov [r14+r12*8],rbp
 inc r12
 cmp r12,rbx
 jae dirs_ascend
 mov rdi,r15
 mov rsi,rbp
 call wjl_parent_length
 mov rbp,rax
 jmp dirs_record
dirs_ascend:
 dec r12
 mov rbp,[r14+r12*8]
 movzx eax,byte ptr [r15+rbp]
 mov [rsp+8],rax
 mov byte ptr [r15+rbp],0
 mov rdi,r15
 mov esi,0x1ff
 mov eax,83
 syscall
 test rax,rax
 jns dirs_ascended
 cmp rax,-17
 jne dirs_io_error
 mov rdi,r15
 call wjl_is_dir_follow
 test rax,rax
 jz dirs_exists_error
dirs_ascended:
 mov rax,[rsp+8]
 mov [r15+rbp],al
 test r12,r12
 jnz dirs_ascend
dirs_ok:
 xor eax,eax
 jmp dirs_free
dirs_nul:
 movabs rax,SEMANTICTAG+6
 jmp dirs_free
dirs_exists_error:
 mov rax,-17
dirs_io_error:
 neg rax
 movabs rdx,STDIOTAG
 or rax,rdx
 jmp dirs_free
dirs_array_capacity:
 mov rax,-12
dirs_alloc_errno:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
dirs_free:
 mov [rsp+40],rax
 cmp qword ptr [rsp+24],0
 je dirs_free_path
 mov rdi,[rsp+24]
 mov rsi,[rsp+16]
 mov eax,11
 syscall
dirs_free_path:
 mov rdi,r15
 lea rsi,[r13+1]
 mov eax,11
 syscall
 mov rax,[rsp+40]
 jmp dirs_return
dirs_capacity:
 mov rax,-12
dirs_alloc_errno_unmapped:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
 jmp dirs_return
dirs_ok_unmapped:
 xor eax,eax
dirs_return:
 RESTORE 88

/* Path::is_dir with the embedded file image's SAME relaxed statx byte.
 * Both metadata errors and non-directory types become false, as in Rust.
 * The fallback follows symlinks; the frozen file helper's lstat fallback
 * deliberately remains untouched and is not called with a new flags domain.
 */
.org 0x1a00
wjl_is_dir_follow:
 SAVE 280
 mov r12,rdi
 movzx ebp,byte ptr [rip+shared_statx_state]
 cmp ebp,2
 je follow_fallback
 mov rdi,rsp
 xor eax,eax
 mov ecx,32
 cld
 rep stosq
 mov edi,-100
 mov rsi,r12
 xor edx,edx
 mov r10d,0xfff
 mov r8,rsp
 mov eax,332
 syscall
 test rax,rax
 js follow_statx_error
 test ebp,ebp
 jnz follow_statx_type
 mov byte ptr [rip+shared_statx_state],1
follow_statx_type:
 movzx eax,word ptr [rsp+28]
 jmp follow_type
follow_statx_error:
 cmp byte ptr [rip+shared_statx_state],1
 je follow_false
 xor edi,edi
 xor esi,esi
 xor edx,edx
 mov r10d,0xfff
 xor r8d,r8d
 mov eax,332
 syscall
 cmp rax,-14
 jne follow_unavailable
 mov byte ptr [rip+shared_statx_state],1
 jmp follow_false
follow_unavailable:
 mov byte ptr [rip+shared_statx_state],2
follow_fallback:
 mov edi,-100
 mov rsi,r12
 mov rdx,rsp
 xor r10d,r10d
 mov eax,262
 syscall
 test rax,rax
 js follow_false
 mov eax,dword ptr [rsp+24]
follow_type:
 and eax,0xf000
 cmp eax,0x4000
 sete al
 movzx eax,al
 jmp follow_return
follow_false:
 xor eax,eax
follow_return:
 RESTORE 280

.org 0x1c00
abi_error:
 movabs rax,ABITAG
 ret
dot_path:
 .asciz "."
snapshot_suffix:
 .asciz ".snapshot.lock"
.org 7960
file_image:
.set shared_statx_state,file_image+8192
.section .note.GNU-stack,"",@progbits
