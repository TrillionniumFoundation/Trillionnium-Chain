/* Platform allocation/ownership ABI only. All typed JSON, accepted filtering,
 * unsigned sorting, deduplication and membership execute existing HIA kernels.
 */
.intel_syntax noprefix
.text
.set ABITAG,0x400000000
.set ALLOCTAG,0x500000000
.set OWNERMAGIC,0x00324b4c414a5754

.globl trnm_worker_journal_ack_lookup_load_v2
.type trnm_worker_journal_ack_lookup_load_v2,@function
trnm_worker_journal_ack_lookup_load_v2:
 test r8,r8
 jz wjals2_bad_argument
 test rdx,rdx
 jz wjals2_bad_argument
 test rcx,rcx
 jz wjals2_bad_argument
 test rsi,rsi
 js wjals2_bad_argument
 test rdi,rdi
 jnz wjals2_admitted
 test rsi,rsi
 jnz wjals2_bad_argument
wjals2_admitted:
 push rbp
 mov rbp,rsp
 sub rsp,160
 mov [rbp-8],rbx
 mov [rbp-16],rdx
 mov [rbp-24],rcx
 mov qword ptr [r8],0
 mov qword ptr [rbp-32],0
 mov qword ptr [rbp-56],0
 mov qword ptr [rbp-72],0
 mov qword ptr [rbp-88],0
 lea rdx,[rbp-32]
 call wjlk2_typed_read_ack_v2
 test rax,rax
 jnz wjals2_read_failed
 mov rdi,[rbp-32]
 lea rsi,[rbp-40]
 lea rdx,[rbp-48]
 call wjlk2_typed_read_view_v2
 test rax,rax
 jnz wjals2_component_failure
 mov rbx,[rbp-40]
 mov rax,[rbx+24]
 cmp rax,100000
 ja wjals2_component_failure
 mov [rbp-112],rax
 shl rax,3
 lea rdi,[rax+64]
 mov [rbp-64],rdi
 lea rdx,[rax+16]
 mov [rbp-96],rdx
 call wjals2_allocate
 cmp rax,-4095
 jae wjals2_allocation_failure
 mov [rbp-56],rax
 mov rdi,[rbp-96]
 add rdi,64+4095
 and rdi,-4096
 mov [rbp-80],rdi
 call wjals2_allocate
 cmp rax,-4095
 jae wjals2_allocation_failure
 mov [rbp-72],rax
 mov rdi,[rbp-40]
 mov rsi,[rbp-48]
 lea rdx,[rax+64]
 mov rcx,[rbp-96]
 mov r8,[rbp-56]
 mov r9,[rbp-64]
 call wjals2_set_hia
 cmp rax,16
 jb wjals2_component_failure
 cmp rax,[rbp-96]
 ja wjals2_component_failure
 mov [rbp-104],rax
 mov rbx,[rbp-72]
 movabs rax,OWNERMAGIC
 mov [rbx],rax
 mov rax,[rbp-80]
 mov [rbx+8],rax
 mov rax,[rbp-104]
 mov [rbx+16],rax
 mov rax,[rbp-112]
 mov [rbx+24],rax
 mov rdx,[rbp-56]
 mov rax,[rdx+16]
 mov [rbx+32],rax
 mov rax,[rdx+24]
 mov [rbx+40],rax
 mov rdx,[rbp-40]
 mov rax,[rdx+32]
 mov [rbx+48],rax
 /* The anonymous mapping supplies the reserved zero word. */
 jmp wjals2_cleanup
wjals2_read_failed:
 mov [rbp-88],rax
 jmp wjals2_cleanup
wjals2_component_failure:
 movabs rax,ABITAG+4
 jmp wjals2_private_failure
wjals2_allocation_failure:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
wjals2_private_failure:
 mov [rbp-88],rax
 mov rdx,[rbp-24]
 mov qword ptr [rdx+16],3
wjals2_cleanup:
 mov rdi,[rbp-56]
 test rdi,rdi
 jz wjals2_cleanup_typed
 mov rsi,[rbp-64]
 mov eax,11
 syscall
 test rax,rax
 jnz wjals2_cleanup_abort
wjals2_cleanup_typed:
 mov rdi,[rbp-32]
 test rdi,rdi
 jz wjals2_cleanup_done
 call wjlk2_typed_read_release_v2
 test rax,rax
 jnz wjals2_cleanup_abort
wjals2_cleanup_done:
 cmp qword ptr [rbp-88],0
 jne wjals2_unpublish
 mov rdi,[rbp-72]
 mov rsi,[rbp-80]
 mov edx,1
 mov eax,10
 syscall
 cmp rax,-4095
 jae wjals2_protection_failed
 mov rdx,[rbp-16]
 mov rax,[rbp-72]
 mov [rdx],rax
 jmp wjals2_return
wjals2_protection_failed:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
 mov [rbp-88],rax
 mov rdx,[rbp-24]
 mov qword ptr [rdx+16],3
wjals2_unpublish:
 mov rdi,[rbp-72]
 test rdi,rdi
 jz wjals2_return
 mov rsi,[rbp-80]
 mov eax,11
 syscall
 test rax,rax
 jnz wjals2_cleanup_abort
wjals2_return:
 mov rax,[rbp-88]
 mov rbx,[rbp-8]
 leave
 ret
.size trnm_worker_journal_ack_lookup_load_v2,.-trnm_worker_journal_ack_lookup_load_v2

wjals2_allocate:
 mov rsi,rdi
 xor edi,edi
 mov edx,3
 mov r10d,0x22
 mov r8,-1
 xor r9d,r9d
 mov eax,9
 syscall
 ret

.globl trnm_worker_journal_ack_lookup_view_v2
.type trnm_worker_journal_ack_lookup_view_v2,@function
trnm_worker_journal_ack_lookup_view_v2:
 test rsi,rsi
 jz wjals2_bad_argument
 test rdx,rdx
 jz wjals2_bad_argument
 test rdi,rdi
 jz wjals2_bad_owner
 movabs rax,OWNERMAGIC
 cmp [rdi],rax
 jne wjals2_bad_owner
 lea rax,[rdi+64]
 mov [rsi],rax
 mov rax,[rdi+16]
 mov [rdx],rax
 xor eax,eax
 ret
.size trnm_worker_journal_ack_lookup_view_v2,.-trnm_worker_journal_ack_lookup_view_v2

.globl trnm_worker_journal_ack_lookup_contains_v2
.type trnm_worker_journal_ack_lookup_contains_v2,@function
trnm_worker_journal_ack_lookup_contains_v2:
 test rdx,rdx
 jz wjals2_bad_argument
 test rdi,rdi
 jz wjals2_bad_owner
 movabs rax,OWNERMAGIC
 cmp [rdi],rax
 jne wjals2_bad_owner
 push rbp
 mov rbp,rsp
 sub rsp,32
 mov [rbp-8],rdx
 mov [rbp-16],rsi
 mov rsi,[rdi+16]
 add rdi,64
 lea rdx,[rbp-16]
 mov ecx,8
 lea r8,[rbp-24]
 mov r9d,8
 call wjals2_contains_hia
 test rax,rax
 jnz wjals2_contains_failed
 mov rdx,[rbp-8]
 mov rax,[rbp-24]
 mov [rdx],rax
 xor eax,eax
 leave
 ret
wjals2_contains_failed:
 movabs rax,ABITAG+4
 leave
 ret
.size trnm_worker_journal_ack_lookup_contains_v2,.-trnm_worker_journal_ack_lookup_contains_v2

.globl trnm_worker_journal_ack_lookup_release_v2
.type trnm_worker_journal_ack_lookup_release_v2,@function
trnm_worker_journal_ack_lookup_release_v2:
 test rdi,rdi
 jz wjals2_bad_owner
 movabs rax,OWNERMAGIC
 cmp [rdi],rax
 jne wjals2_bad_owner
 mov rsi,[rdi+8]
 mov eax,11
 syscall
 cmp rax,-4095
 jae wjals2_release_failed
 xor eax,eax
 ret
wjals2_release_failed:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
 ret
.size trnm_worker_journal_ack_lookup_release_v2,.-trnm_worker_journal_ack_lookup_release_v2

.globl trnm_worker_journal_ack_lookup_is_task_acked_v2
.type trnm_worker_journal_ack_lookup_is_task_acked_v2,@function
trnm_worker_journal_ack_lookup_is_task_acked_v2:
 test r9,r9
 jz wjals2_bad_argument
 test rcx,rcx
 jz wjals2_bad_argument
 test r8,r8
 jz wjals2_bad_argument
 push rbp
 mov rbp,rsp
 sub rsp,64
 mov [rbp-8],rdx
 mov [rbp-16],rcx
 mov [rbp-24],r8
 mov qword ptr [rbp-32],0
 lea rdx,[rbp-32]
 mov rcx,r8
 mov r8,r9
 call trnm_worker_journal_ack_lookup_load_v2
 test rax,rax
 jnz wjals2_is_return
 mov rdi,[rbp-32]
 mov rsi,[rbp-8]
 lea rdx,[rbp-40]
 call trnm_worker_journal_ack_lookup_contains_v2
 mov [rbp-48],rax
 mov rdi,[rbp-32]
 call trnm_worker_journal_ack_lookup_release_v2
 test rax,rax
 jnz wjals2_cleanup_abort
 mov rax,[rbp-48]
 test rax,rax
 jnz wjals2_is_private_error
 mov rdx,[rbp-16]
 mov rax,[rbp-40]
 mov [rdx],rax
 xor eax,eax
 jmp wjals2_is_return
wjals2_is_private_error:
 mov rdx,[rbp-24]
 mov qword ptr [rdx+16],3
wjals2_is_return:
 leave
 ret
.size trnm_worker_journal_ack_lookup_is_task_acked_v2,.-trnm_worker_journal_ack_lookup_is_task_acked_v2

wjals2_bad_argument:
 movabs rax,ABITAG+1
 ret
wjals2_bad_owner:
 movabs rax,ABITAG+2
 ret
wjals2_cleanup_abort:
 call abort@PLT
 ud2
.section .note.GNU-stack,"",@progbits
