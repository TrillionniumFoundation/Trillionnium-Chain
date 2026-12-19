/* Versioned Linux ABI/resource control; business decisions stay in HIA.
 * The 4096-byte owned frame retains all platform locals across Rust calls.
 * Old logical locals occupy [0,2232), result [2304,2624), control [2624,2664).
 * No caller stack pointer, clock callback or Rust unwind crosses this ABI.
 */
.set CONT_MAGIC,0x33304b5443415057
.set VIEW_MAGIC,0x3330575643415057
.set RESULT_MAGIC,0x3330435455415057
.set RELEASE_MAGIC,0x3330524350415057
.section .text
.globl trnm_worker_private_automatic_prepare_v3
.type trnm_worker_private_automatic_prepare_v3,@function
trnm_worker_private_automatic_prepare_v3:
 SAVE 56
 mov [rsp],rdi
 mov [rsp+8],rsi
 mov [rsp+16],rdx
 mov [rsp+24],rcx
 mov [rsp+32],r8
 mov [rsp+40],r9
 lea rax,[rip+wpm_context]
 cmp rdi,rax
 jne continuation_bad
 test r9,r9
 jz continuation_bad
 test r9,7
 jnz continuation_bad
 test rsi,rsi
 jz continuation_bad
 test rcx,rcx
 jz continuation_bad
 mov esi,4096
 call wpa_map
 cmp rax,-4095
 jae continuation_allocation
 mov rbp,rax
 mov rdi,rax
 mov rsi,rsp
 mov ecx,5
 cld
 rep movsq
 lea rbx,[rbp+2304]
 mov [rbp+40],rbx
 mov qword ptr [rbp+48],-1
 mov qword ptr [rbp+56],-1
 movabs rax,CONT_MAGIC
 mov [rbp+2624],rax
 mov qword ptr [rbp+2632],3
 mov qword ptr [rbp+2640],1
 mov qword ptr [rbp+2648],1
 movabs rax,RESULT_MAGIC
 mov [rbx],rax
 mov qword ptr [rbx+8],3
 movabs rax,0x8000000000000000
 mov [rbx+80],rax
 mov [rbx+88],rax
 mov rax,[rsp+40]
 mov [rax],rbp
 jmp wpa_begin_admission
continuation_allocation:
 neg rax
 movabs rdx,ALLOCTAG
 or rax,rdx
 RESTORE 56
continuation_bad:
 movabs rax,ABITAG+3
 RESTORE 56
.size trnm_worker_private_automatic_prepare_v3,.-trnm_worker_private_automatic_prepare_v3

/* Only the safe Rust owner calls this after acquiring its actual MutexGuard.
 * Open/flock/metadata failures return with the context and optional File held.
 */
.globl trnm_worker_private_automatic_acquire_v3
.type trnm_worker_private_automatic_acquire_v3,@function
trnm_worker_private_automatic_acquire_v3:
 SAVE 56
 call continuation_validate
 test eax,eax
 jnz continuation_bad
 cmp qword ptr [rdi+2640],2
 jne continuation_bad
 cmp qword ptr [rdi+2656],0
 jne continuation_bad
 mov rbp,rdi
 lea rbx,[rbp+2304]
 mov qword ptr [rbp+2656],1
 jmp wpa_continue_resources
.size trnm_worker_private_automatic_acquire_v3,.-trnm_worker_private_automatic_acquire_v3

.globl trnm_worker_private_automatic_resume_v3
.type trnm_worker_private_automatic_resume_v3,@function
trnm_worker_private_automatic_resume_v3:
 SAVE 56
 call continuation_validate
 test eax,eax
 jnz continuation_bad
 cmp qword ptr [rdi+2640],3
 jne continuation_bad
 cmp qword ptr [rdi+2656],1
 jne continuation_bad
 cmp qword ptr [rdi+112],1
 jne continuation_bad
 cmp qword ptr [rdi+2552],0
 jne continuation_bad
 mov rbp,rdi
 lea rbx,[rbp+2304]
 /* Explicit Rust sample representation; no fabricated POSIX sec/nsec. */
 movabs rax,0x33304b4c43535257
 mov [rbx+192],rax
 mov qword ptr [rbx+200],3
 mov qword ptr [rbx+208],1
 mov [rbx+232],rsi
 mov [rbx+240],rdx
 mov qword ptr [rbx+248],1
 jmp wpa_continue_record
.size trnm_worker_private_automatic_resume_v3,.-trnm_worker_private_automatic_resume_v3

/* Internal live-token validation. The caller provides an owned readable token;
 * probing arbitrary/unmapped pointers is outside this unsafe C contract. */
continuation_validate:
 test rdi,rdi
 jz continuation_invalid
 test rdi,4095
 jnz continuation_invalid
 movabs rax,CONT_MAGIC
 cmp [rdi+2624],rax
 jne continuation_invalid
 cmp qword ptr [rdi+2632],3
 jne continuation_invalid
 cmp qword ptr [rdi+2648],1
 jne continuation_invalid
 lea rax,[rip+wpm_context]
 cmp [rdi],rax
 jne continuation_invalid
 mov rax,[rdi+2640]
 cmp rax,1
 jb continuation_invalid
 cmp rax,5
 ja continuation_invalid
 xor eax,eax
 ret
continuation_invalid:
 mov eax,1
 ret

/* A view is a read-only description of live mappings, never an owning result.
 * Its pointers are borrowed only until the next acquire/resume/release call.
 */
.globl trnm_worker_private_automatic_view_v3
.type trnm_worker_private_automatic_view_v3,@function
trnm_worker_private_automatic_view_v3:
 SAVE 56
 call continuation_validate
 test eax,eax
 jnz continuation_bad
 test rsi,rsi
 jz continuation_bad
 mov rax,rsi
 add rax,512
 jc continuation_bad
 cmp rax,rdi
 jbe continuation_view_disjoint
 lea rdx,[rdi+4096]
 cmp rsi,rdx
 jb continuation_bad
continuation_view_disjoint:
 mov rbp,rdi
 mov rbx,rsi
 mov rdi,rsi
 xor eax,eax
 mov ecx,64
 cld
 rep stosq
 movabs rax,VIEW_MAGIC
 mov [rbx],rax
 mov qword ptr [rbx+8],3
 mov rax,[rbp+2640]
 mov [rbx+16],rax
 mov rax,[rbp+120]
 mov [rbx+24],rax
 mov rax,[rbp+48]
 mov [rbx+32],rax
 mov rax,[rbp+112]
 mov [rbx+40],rax
 mov [rbx+48],rbp
 mov qword ptr [rbx+56],4096
 mov rax,[rbp+128]
 test rax,rax
 jz continuation_view_no_history
 add rax,[rbp+32]
 mov [rbx+64],rax
 mov rax,[rbp+144]
 mov [rbx+72],rax
continuation_view_no_history:
 cmp qword ptr [rbp+2328],3
 jne continuation_view_no_diagnostic
 cmp qword ptr [rbp+2336],9
 jne continuation_view_no_diagnostic
 mov rax,[rbp+904]
 mov [rbx+80],rax
 mov rax,[rbp+2600]
 mov [rbx+88],rax
 mov rax,[rbp+912]
 mov [rbx+96],rax
continuation_view_no_diagnostic:
 mov rax,[rbp+2648]
 mov [rbx+104],rax
 mov rax,[rbp+2552]
 mov [rbx+112],rax
 lea rdi,[rbx+128]
 lea rsi,[rbp+2304]
 mov ecx,40
 rep movsq
 lea rsi,[rbp+720]
 mov ecx,8
 rep movsq
 xor eax,eax
 RESTORE 56
.size trnm_worker_private_automatic_view_v3,.-trnm_worker_private_automatic_view_v3

/* Every valid release consumes the frame before its first cleanup operation.
 * Even an eventual munmap error leaves an inactive mapping: retry is forbidden.
 * Invalid-ABI returns occur before writes or resource operations.
 */
.globl trnm_worker_private_automatic_release_v3
.type trnm_worker_private_automatic_release_v3,@function
trnm_worker_private_automatic_release_v3:
 SAVE 56
 call continuation_validate
 test eax,eax
 jnz continuation_bad
 test rsi,rsi
 jz continuation_bad
 mov rax,rsi
 add rax,80
 jc continuation_bad
 cmp rax,rdi
 jbe continuation_release_disjoint
 lea rdx,[rdi+4096]
 cmp rsi,rdx
 jb continuation_bad
continuation_release_disjoint:
 mov rbp,rdi
 mov r15,rsi
 lea rbx,[rbp+2304]
 mov r14,[rbp+48]
 mov r13,[rbp+56]
 xor r12d,r12d
 cmp qword ptr [rbp+112],0
 je continuation_no_context
 mov r12,[rbp]
continuation_no_context:
 mov rdx,[rbp+2640]
 mov qword ptr [rbp+2648],0
 mov qword ptr [rbp+2640],6
 mov qword ptr [rbp+48],-1
 mov qword ptr [rbp+56],-1
 mov qword ptr [rbp+112],0
 mov qword ptr [rbp],0
 mov rdi,r15
 xor eax,eax
 mov ecx,10
 cld
 rep stosq
 movabs rax,RELEASE_MAGIC
 mov [r15],rax
 mov qword ptr [r15+8],3
 mov [r15+16],rdx
 movabs rax,0x8000000000000000
 mov [r15+24],rax
 mov [r15+32],rax
 mov [r15+40],rax
 cmp r13,-1
 je continuation_free_record
 mov rdi,r13
 call wpm_file_close
 mov [r15+24],rax
continuation_free_record:
 cmp qword ptr [rbp+816],0
 je continuation_free_record_request
 mov rdi,[rbp+816]
 mov rsi,[rbp+824]
 mov eax,11
 syscall
continuation_free_record_request:
 cmp qword ptr [rbp+800],0
 je continuation_free_commitment
 mov rdi,[rbp+800]
 mov rsi,[rbp+808]
 mov eax,11
 syscall
continuation_free_commitment:
 cmp qword ptr [rbp+784],0
 je continuation_free_diagnostic
 mov rdi,[rbp+784]
 mov rsi,[rbp+792]
 mov eax,11
 syscall
continuation_free_diagnostic:
 cmp qword ptr [rbp+904],0
 je continuation_free_history
 mov rdi,[rbp+904]
 mov rsi,[rbp+912]
 mov eax,11
 syscall
continuation_free_history:
 cmp qword ptr [rbp+128],0
 je continuation_close_file
 mov rdi,[rbp+128]
 mov rsi,[rbp+136]
 mov eax,11
 syscall
continuation_close_file:
 lea rax,[rip+wpm_context]
 mov eax,dword ptr [rax+16]
 mov [r15+48],rax
 cmp r14,-1
 je continuation_release_context
 mov rdi,r14
 call wpm_file_close
 mov [r15+32],rax
 mov rdi,r14
 mov esi,1
 xor edx,edx
 mov eax,72
 syscall
 mov [r15+40],rax
continuation_release_context:
 lea rax,[rip+wpm_context]
 mov eax,dword ptr [rax+16]
 mov [r15+56],rax
 test r12,r12
 jz continuation_free_path
 mov rdi,r12
 call wpm_context_release
continuation_free_path:
 lea rax,[rip+wpm_context]
 mov eax,dword ptr [rax+16]
 mov [r15+64],rax
 cmp qword ptr [rbp+88],0
 je continuation_free_parent
 mov rdi,[rbp+88]
 mov rsi,[rbp+96]
 mov eax,11
 syscall
continuation_free_parent:
 cmp qword ptr [rbp+64],0
 je continuation_release_frame
 mov rdi,[rbp+64]
 mov rsi,[rbp+104]
 mov eax,11
 syscall
continuation_release_frame:
 mov rdi,rbp
 mov esi,4096
 mov eax,11
 syscall
 mov [r15+72],rax
 test rax,rax
 js continuation_release_errno
 xor eax,eax
 RESTORE 56
continuation_release_errno:
 neg rax
 movabs rdx,STDIOTAG
 or rax,rdx
 RESTORE 56
.size trnm_worker_private_automatic_release_v3,.-trnm_worker_private_automatic_release_v3
