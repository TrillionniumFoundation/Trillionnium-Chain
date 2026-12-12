/* Complete next_task_id. Lock and writer share the exact same file image and
 * statx cache through the linked section layout. File admission, snapshot lock,
 * scalar/pretty-JSON advance and atomic replacement call actual HIA products.
 */
.intel_syntax noprefix
.text
.set .LWJN_STDIO,0x100000000
.set .LWJN_SEMANTIC,0x300000000
.set .LWJN_ABI,0x400000000
.set .LWJN_INTERNAL,0x600000000
.set .LWJN_STATE_CAPACITY,13
.set .LWJN_ID_EXHAUSTED,14
.set .LWJN_RESULT_MAGIC,0x00315458454e4a57
.set .LWJN_NORMAL_MAGIC,0x31304d524f4e4a57
.set .Lwjn_file_open,wjw_file_image+1768
.set .Lwjn_file_named,wjw_file_image+4072
.set .Lwjn_file_snapshot,wjw_file_image+4840
.set .Lwjn_file_release,wjw_file_image+5096
.set .Lwjn_file_metadata,wjw_file_image+5608
.set .Lwjn_file_stdout,wjw_file_image+6120
.set .Lwjn_file_init,wjw_file_image+7400
.set .Lwjn_file_stdin,wjw_file_image+7912
.set .Lwjn_lock_snapshot,wjn_lock_image+3048
.set .Lwjn_lock_release,wjn_lock_image+4584

.macro WJN_SAVE amount
 push rbx
 push rbp
 push r12
 push r13
 push r14
 push r15
 sub rsp,\amount
.endm
.macro WJN_RESTORE amount
 add rsp,\amount
 pop r15
 pop r14
 pop r13
 pop r12
 pop rbp
 pop rbx
 ret
.endm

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
 lea rdi,[rip+.Lwjn_main]
 call __libc_start_main@PLT
 ud2
.size _start,.-_start

/* Normal request32B: command1 next_task_id or2 parser, raw-span length,0,0.
 * Response64B: WJNORM01,status,first six result words. One flush per reply.
 */
.type .Lwjn_main,@function
.Lwjn_main:
 WJN_SAVE 8472
 mov r12,rdi
 call .Lwjn_file_init
 cmp r12,1
 jne .Lwjn_normal_bad_initial
 xor r12d,r12d
 xor r13d,r13d
 lea rbx,[rsp+256]
 mov qword ptr [rbx],0
 mov qword ptr [rbx+8],0
.Lwjn_normal_request:
 mov rdi,rbx
 mov rsi,rsp
 mov edx,1
 call .Lwjn_file_stdin
 test rax,rax
 jz .Lwjn_normal_success
 cmp rax,1
 jne .Lwjn_normal_bad
 lea rsi,[rsp+1]
 mov edx,31
 call .Lwjn_normal_read_exact
 cmp eax,1
 jne .Lwjn_normal_bad
 mov rax,[rsp]
 dec rax
 cmp rax,1
 ja .Lwjn_normal_bad
 cmp qword ptr [rsp+16],0
 jne .Lwjn_normal_bad
 cmp qword ptr [rsp+24],0
 jne .Lwjn_normal_bad
 mov r14,[rsp+8]
 inc r14
 jz .Lwjn_normal_resource
 test r14,r14
 js .Lwjn_normal_resource
 xor edi,edi
 mov rsi,r14
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 cmp rax,-4095
 jae .Lwjn_normal_resource
 mov r12,rax
 mov rsi,r12
 mov rdx,[rsp+8]
 call .Lwjn_normal_read_exact
 cmp eax,1
 jne .Lwjn_normal_bad
 cmp qword ptr [rsp],2
 je .Lwjn_normal_parse
 mov rdi,r12
 mov rsi,[rsp+8]
 lea rdx,[rsp+48]
 call trnm_worker_journal_next_task_id_v1
 jmp .Lwjn_normal_response
.Lwjn_normal_parse:
 mov r15,r14
 xor edi,edi
 mov rsi,r15
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 cmp rax,-4095
 jae .Lwjn_normal_resource
 mov r13,rax
 mov rdi,r12
 mov rsi,[rsp+8]
 lea rdx,[rsp+48]
 mov rcx,r13
 mov r8,[rsp+8]
 call trnm_worker_state_parse_v1
.Lwjn_normal_response:
 mov [rsp+40],rax
 call .Lwjn_normal_unmap
 test eax,eax
 jnz .Lwjn_normal_resource
 movabs rax,.LWJN_NORMAL_MAGIC
 mov [rsp+32],rax
 lea rsi,[rsp+32]
 mov edx,64
 call .Lwjn_file_stdout
 test rax,rax
 jnz .Lwjn_normal_resource
 jmp .Lwjn_normal_request
.Lwjn_normal_success:
 xor ebp,ebp
 jmp .Lwjn_normal_exit
.Lwjn_normal_bad_initial:
 xor r12d,r12d
 xor r13d,r13d
.Lwjn_normal_bad:
 mov ebp,64
 jmp .Lwjn_normal_exit
.Lwjn_normal_resource:
 mov ebp,71
.Lwjn_normal_exit:
 call .Lwjn_normal_unmap
 test eax,eax
 jz .Lwjn_normal_return
 mov ebp,71
.Lwjn_normal_return:
 mov eax,ebp
 WJN_RESTORE 8472
.size .Lwjn_main,.-.Lwjn_main

.Lwjn_normal_unmap:
 push rbp
 xor ebp,ebp
 test r13,r13
 jz .Lwjn_normal_unmap_input
 mov rdi,r13
 mov rsi,r15
 mov eax,11
 syscall
 test rax,rax
 jz .Lwjn_normal_unmap_scratch_ok
 mov ebp,1
.Lwjn_normal_unmap_scratch_ok:
 xor r13d,r13d
.Lwjn_normal_unmap_input:
 test r12,r12
 jz .Lwjn_normal_unmap_done
 mov rdi,r12
 mov rsi,r14
 mov eax,11
 syscall
 test rax,rax
 jz .Lwjn_normal_unmap_input_ok
 mov ebp,1
.Lwjn_normal_unmap_input_ok:
 xor r12d,r12d
.Lwjn_normal_unmap_done:
 mov eax,ebp
 pop rbp
 ret
.Lwjn_normal_read_exact:
 push r12
 push r13
 push r14
 mov r12,rsi
 mov r13,rdx
.Lwjn_normal_read_loop:
 test r13,r13
 jz .Lwjn_normal_read_ok
 mov rdi,rbx
 mov rsi,r12
 mov rdx,r13
 call .Lwjn_file_stdin
 cmp rax,-4
 je .Lwjn_normal_read_loop
 test rax,rax
 jle .Lwjn_normal_read_bad
 add r12,rax
 sub r13,rax
 jmp .Lwjn_normal_read_loop
.Lwjn_normal_read_ok:
 mov eax,1
 jmp .Lwjn_normal_read_return
.Lwjn_normal_read_bad:
 xor eax,eax
.Lwjn_normal_read_return:
 pop r14
 pop r13
 pop r12
 ret

.set .LN_READ,0
.set .LN_SCRATCH,4112
.set .LN_STAT,8224
.set .LN_SNAPSHOT,8368
.set .LN_ADVANCE_INPUT,8496
.set .LN_ADVANCE_OUTPUT,8512
.set .LN_ADVANCE_SCRATCH,8576
.set .LN_STATUS,8600
.set .LN_FD,8608
.set .LN_READ_LENGTH,8616
.set .LN_FILE_OWNER,8624
.set .LN_LOCK_OWNER,8632
.set .LN_ADVANCE_COUNT,8640
.set .LN_NEW_ID,8648

.p2align 4,0x90
.globl trnm_worker_journal_next_task_id_v1
.type trnm_worker_journal_next_task_id_v1,@function
trnm_worker_journal_next_task_id_v1:
 test rdx,rdx
 jz .Lwjn_next_abi
 test rsi,rsi
 js .Lwjn_next_abi
 mov r10,rdx
 add r10,80
 jc .Lwjn_next_abi
 test rsi,rsi
 jz .Lwjn_next_admitted
 test rdi,rdi
 jz .Lwjn_next_abi
 mov r9,rdi
 add r9,rsi
 jc .Lwjn_next_abi
 cmp rdi,r10
 jae .Lwjn_next_admitted
 cmp rdx,r9
 jb .Lwjn_next_abi
.Lwjn_next_admitted:
 WJN_SAVE 8680
 mov r12,rdi
 mov r13,rsi
 mov r14,rdx
 mov rbp,rsp
 mov qword ptr [rbp+.LN_FILE_OWNER],0
 mov qword ptr [rbp+.LN_LOCK_OWNER],0
 mov qword ptr [rbp+.LN_STATUS],0
 mov qword ptr [rbp+.LN_READ_LENGTH],0
 mov rdi,r14
 xor eax,eax
 mov ecx,10
 cld
 rep stosq
 movabs rax,.LWJN_RESULT_MAGIC
 mov [r14],rax
 mov rdi,r12
 mov rsi,r13
 lea rdx,[rbp+.LN_LOCK_OWNER]
 call .Lwjn_lock_snapshot
 test rax,rax
 jnz .Lwjn_next_status
 mov rdi,r12
 mov rsi,r13
 xor edx,edx
 xor ecx,ecx
 lea r8,[rbp+.LN_FILE_OWNER]
 call .Lwjn_file_open
 test rax,rax
 jz .Lwjn_next_opened
 movabs rdx,.LWJN_STDIO+2
 cmp rax,rdx
 jne .Lwjn_next_status
 /* ENOENT from the complete open_regular helper alone selects the default,
  * including its initial metadata failure. Later read/check errors do not. */
 mov qword ptr [rbp+.LN_ADVANCE_INPUT],1000
 jmp .Lwjn_next_advance
.Lwjn_next_opened:
 mov rdi,[rbp+.LN_FILE_OWNER]
 lea rsi,[rbp+.LN_SNAPSHOT]
 call .Lwjn_file_snapshot
 test rax,rax
 jnz .Lwjn_next_status
 mov rdi,[rbp+.LN_SNAPSHOT+16]
 mov [rbp+.LN_FD],rdi
 lea rsi,[rip+.Lwjn_empty_path]
 mov edx,0x1000
 lea rcx,[rbp+.LN_STAT]
 call .Lwjn_file_metadata
 test rax,rax
 js .Lwjn_next_stdio
 cmp qword ptr [rbp+.LN_STAT+48],4096
 ja .Lwjn_next_capacity
.Lwjn_next_read:
 mov rax,[rbp+.LN_READ_LENGTH]
 mov edx,4097
 sub rdx,rax
 jz .Lwjn_next_read_done
 lea rsi,[rbp+.LN_READ+rax]
 mov rdi,[rbp+.LN_FD]
 xor eax,eax
 syscall
 cmp rax,-4
 je .Lwjn_next_read
 test rax,rax
 js .Lwjn_next_stdio
 jz .Lwjn_next_read_done
 add [rbp+.LN_READ_LENGTH],rax
 jmp .Lwjn_next_read
.Lwjn_next_read_done:
 cmp qword ptr [rbp+.LN_READ_LENGTH],4096
 ja .Lwjn_next_capacity
 mov rdi,[rbp+.LN_FILE_OWNER]
 call .Lwjn_file_named
 test rax,rax
 jnz .Lwjn_next_status
 lea rdi,[rbp+.LN_READ]
 mov rsi,[rbp+.LN_READ_LENGTH]
 mov rdx,r14
 lea rcx,[rbp+.LN_SCRATCH]
 mov r8d,4097
 call trnm_worker_state_parse_v1
 mov [rbp+.LN_STATUS],rax
 /* The state File is scoped to the match arm. Its checked close occurs before
  * increment/encoding/entropy/atomic_write, with the snapshot guard still held. */
 mov rdi,[rbp+.LN_FILE_OWNER]
 call .Lwjn_file_release
 mov qword ptr [rbp+.LN_FILE_OWNER],0
 cmp qword ptr [rbp+.LN_STATUS],0
 jne .Lwjn_next_finish
 mov rax,[r14+8]
 mov [rbp+.LN_ADVANCE_INPUT],rax
.Lwjn_next_advance:
 lea rdi,[rbp+.LN_ADVANCE_OUTPUT]
 mov ecx,51
 mov eax,0xa5
 rep stosb
 lea rdi,[rbp+.LN_ADVANCE_SCRATCH]
 mov ecx,17
 mov eax,0x9c
 rep stosb
 lea rdi,[rbp+.LN_ADVANCE_INPUT]
 mov esi,8
 lea rdx,[rbp+.LN_ADVANCE_OUTPUT]
 mov ecx,51
 lea r8,[rbp+.LN_ADVANCE_SCRATCH]
 mov r9d,17
 call trnm_worker_task_state_hia_v1
 mov eax,eax
 mov [rbp+.LN_ADVANCE_COUNT],rax
 lea rsi,[rbp+.LN_ADVANCE_SCRATCH]
 mov ecx,17
.Lwjn_advance_scratch_check:
 cmp byte ptr [rsi],0x9c
 jne .Lwjn_next_internal
 inc rsi
 dec ecx
 jnz .Lwjn_advance_scratch_check
 cmp dword ptr [rbp+.LN_ADVANCE_COUNT],0xfffffffd
 je .Lwjn_advance_exhausted_response
 mov rax,[rbp+.LN_ADVANCE_COUNT]
 cmp rax,32
 jb .Lwjn_next_internal
 cmp rax,51
 ja .Lwjn_next_internal
 lea rsi,[rbp+.LN_ADVANCE_OUTPUT+rax]
 mov ecx,51
 sub rcx,rax
.Lwjn_advance_tail_check:
 test rcx,rcx
 jz .Lwjn_advance_identity_check
 cmp byte ptr [rsi],0xa5
 jne .Lwjn_next_internal
 inc rsi
 dec rcx
 jmp .Lwjn_advance_tail_check
.Lwjn_advance_identity_check:
 mov rax,[rbp+.LN_ADVANCE_OUTPUT]
 test rax,rax
 jz .Lwjn_next_internal
 mov [rbp+.LN_NEW_ID],rax
 dec rax
 cmp rax,[rbp+.LN_ADVANCE_INPUT]
 jne .Lwjn_next_internal
 mov rdi,r12
 mov rsi,r13
 lea rdx,[rbp+.LN_ADVANCE_OUTPUT+8]
 mov rcx,[rbp+.LN_ADVANCE_COUNT]
 sub rcx,8
 call trnm_worker_journal_atomic_write_v1
 test rax,rax
 jnz .Lwjn_next_status
 mov rax,[rbp+.LN_NEW_ID]
 mov [r14+8],rax
 jmp .Lwjn_next_finish
.Lwjn_advance_exhausted_response:
 cmp qword ptr [rbp+.LN_ADVANCE_INPUT],-1
 jne .Lwjn_next_internal
 lea rsi,[rbp+.LN_ADVANCE_OUTPUT]
 mov ecx,51
.Lwjn_advance_exhausted_unchanged:
 cmp byte ptr [rsi],0xa5
 jne .Lwjn_next_internal
 inc rsi
 dec ecx
 jnz .Lwjn_advance_exhausted_unchanged
 movabs rax,.LWJN_SEMANTIC+.LWJN_ID_EXHAUSTED
 jmp .Lwjn_next_status
.Lwjn_next_capacity:
 movabs rax,.LWJN_SEMANTIC+.LWJN_STATE_CAPACITY
 jmp .Lwjn_next_status
.Lwjn_next_stdio:
 neg rax
 movabs rdx,.LWJN_STDIO
 or rax,rdx
 jmp .Lwjn_next_status
.Lwjn_next_internal:
 movabs rax,.LWJN_INTERNAL+1
.Lwjn_next_status:
 mov [rbp+.LN_STATUS],rax
.Lwjn_next_finish:
 cmp qword ptr [rbp+.LN_FILE_OWNER],0
 je .Lwjn_next_drop_lock
 mov rdi,[rbp+.LN_FILE_OWNER]
 call .Lwjn_file_release
 mov qword ptr [rbp+.LN_FILE_OWNER],0
.Lwjn_next_drop_lock:
 cmp qword ptr [rbp+.LN_LOCK_OWNER],0
 je .Lwjn_next_return
 mov rdi,[rbp+.LN_LOCK_OWNER]
 call .Lwjn_lock_release
 mov qword ptr [rbp+.LN_LOCK_OWNER],0
.Lwjn_next_return:
 movabs rax,.LWJN_RESULT_MAGIC
 mov [r14],rax
 mov rax,[rbp+.LN_STATUS]
 test rax,rax
 jz .Lwjn_next_return_success
 mov qword ptr [r14+8],0
.Lwjn_next_return_success:
 WJN_RESTORE 8680
.Lwjn_next_abi:
 movabs rax,.LWJN_ABI
 ret
.size trnm_worker_journal_next_task_id_v1,.-trnm_worker_journal_next_task_id_v1

.section .rodata
.Lwjn_empty_path: .asciz ""

.include "state_parser_linux_x64.S"

/* This head must be immediately followed by writer's original8192B file RX
 * and4096B RW page. Their concatenation is the exact qualified lock image. */
.section .wjl_rx,"ax",@progbits
.balign 4096
.globl wjn_lock_image
.hidden wjn_lock_image
wjn_lock_image:
.incbin "worker_journal_lock.head"
.section .note.GNU-stack,"",@progbits
