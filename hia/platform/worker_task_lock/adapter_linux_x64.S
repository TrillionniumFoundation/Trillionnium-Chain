/* Native platform ownership only. task_lock_path runs in genuine HIA.
 * The exact qualified journal image owns mkdir/open/flock/check/close/state.
 * TaskExecutionLock adds the original explicit Unlock before File::drop.
 */
.intel_syntax noprefix
.set ABITAG,0x400000000
.set ALLOCTAG,0x500000000
.set INTERNALTAG,0x600000000
.set FILEMAGIC,0x31454c49464a5754
.include "lock_offsets.inc"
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
.text
.hidden wtl_path_hia
.globl trnm_worker_task_lock_acquire_v1
.type trnm_worker_task_lock_acquire_v1,@function
trnm_worker_task_lock_acquire_v1:
 test rcx,rcx
 jz wtl_argument_error
 test r8,r8
 jz wtl_argument_error
 movabs rax,0x7fffffffffffff7f
 cmp rsi,rax
 ja wtl_argument_error
 test rsi,rsi
 jz wtl_valid
 test rdi,rdi
 jz wtl_argument_error
wtl_valid:
 SAVE 120
 mov [rsp],rdi
 mov [rsp+8],rsi
 mov [rsp+16],rdx
 mov [rsp+24],rcx
 mov [rsp+32],r8
 mov qword ptr [rsp+40],0
 mov qword ptr [rsp+48],0
 lea rax,[rsi+24]
 mov [rsp+64],rax
 add rsi,96
 mov [rsp+72],rsi
 mov rsi,rax
 call wtl_map
 cmp rax,-4095
 jae wtl_allocate_error
 mov [rsp+40],rax
 mov rdi,rax
 movabs rax,0x31485441504c5457
 mov [rdi],rax
 mov rax,[rsp+16]
 mov [rdi+8],rax
 mov rcx,[rsp+8]
 mov [rdi+16],rcx
 add rdi,24
 mov rsi,[rsp]
 cld
 rep movsb
 mov rsi,[rsp+72]
 call wtl_map
 cmp rax,-4095
 jae wtl_allocate_error
 mov [rsp+48],rax
 mov rdi,[rsp+40]
 mov rsi,[rsp+64]
 mov rdx,rax
 mov rcx,[rsp+72]
 lea r8,[rsp+80]
 xor r9d,r9d
 call wtl_path_hia
 test eax,eax
 jnz wtl_internal_error
 mov rdi,[rsp+48]
 movabs rax,0x3130304f504c5457
 cmp [rdi],rax
 jne wtl_internal_error
 mov rsi,[rdi+8]
 mov rax,[rsp+72]
 sub rax,16
 cmp rsi,rax
 ja wtl_internal_error
 add rdi,16
 mov rdx,[rsp+24]
 mov rcx,[rsp+32]
 call wtl_try_lock_path
 jmp wtl_cleanup
wtl_internal_error:
 movabs rax,INTERNALTAG
 jmp wtl_cleanup
wtl_allocate_error:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
wtl_cleanup:
 mov [rsp+56],rax
 mov rdi,[rsp+48]
 test rdi,rdi
 jz wtl_cleanup_request
 mov rsi,[rsp+72]
 mov eax,11
 syscall
wtl_cleanup_request:
 mov rdi,[rsp+40]
 test rdi,rdi
 jz wtl_return
 mov rsi,[rsp+64]
 mov eax,11
 syscall
wtl_return:
 mov rax,[rsp+56]
 RESTORE 120
.size trnm_worker_task_lock_acquire_v1,.-trnm_worker_task_lock_acquire_v1

.globl trnm_worker_task_lock_snapshot_v1
.type trnm_worker_task_lock_snapshot_v1,@function
trnm_worker_task_lock_snapshot_v1:
 jmp wtl_snapshot
.size trnm_worker_task_lock_snapshot_v1,.-trnm_worker_task_lock_snapshot_v1

.globl trnm_worker_task_lock_release_v1
.type trnm_worker_task_lock_release_v1,@function
trnm_worker_task_lock_release_v1:
 test rdi,rdi
 jz wtl_argument_error
 movabs rax,FILEMAGIC
 cmp [rdi],rax
 jne wtl_argument_error
 push rbx
 mov rbx,rdi
 mov rdi,[rbx+16]
 cmp rdi,-1
 je wtl_release_file
 /* Original Drop ignores one actual rustix flock(Unlock) result. It does
  * not retry EINTR. Closing alone is insufficient when a dup/fork retains
  * the same open file description. No pathname is unlinked or truncated. */
 mov esi,8
 mov eax,73
 syscall
wtl_release_file:
 mov rdi,rbx
 pop rbx
 jmp wtl_release
.size trnm_worker_task_lock_release_v1,.-trnm_worker_task_lock_release_v1

wtl_argument_error:
 movabs rax,ABITAG
 ret
wtl_map:
 xor edi,edi
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 ret

.section .wtl_lock_rx,"ax",@progbits
.balign 4096
.hidden wtl_lock_image
wtl_lock_image:
.incbin "lock-image.rx"
.section .wtl_lock_rw,"aw",@progbits
.balign 4096
.incbin "lock-image.rw"
.section .note.GNU-stack,"",@progbits
