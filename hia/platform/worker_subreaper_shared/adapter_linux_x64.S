/* A callable process-wide install Once plus per-call original install state.
 * The existing install image is embedded at +4096 without changing any syscall
 * body. Its publication instruction alone is bridged to return. The new Once
 * follows the pinned Rust 1.95 futex state machine for this non-panicking SET
 * initializer; syscall failure is a completed, permanently cached value.
 */
.intel_syntax noprefix
.text
.globl _start, shared_install, shared_snapshot, shared_release
.set MEMORY,1114112
.set COOKIE,600
.set RESULT,768
.set MAGIC,0x3130303043485357 /* WSHC0001 */
.set install_body,.Lstart + 4096 + 176 + 0x17e - 232
.set once_word,.Lstart + 36864 - 232
.set cache_value,once_word + 4
.set cache_errno,once_word + 8
.set set_attempts,once_word + 16
.set call_count,once_word + 24
.set wait_attempts,once_word + 32
_start:
.Lstart:
    cmp qword ptr [rsp],1
    jne protocol_failure
    sub rsp,16
normal_read:
    xor edi,edi
    mov rsi,rsp
    mov edx,1
    xor eax,eax
    syscall
    cmp rax,-4
    je normal_read
    test rax,rax
    js execution_failure
    jz normal_exit
    cmp byte ptr [rsp],1
    jne protocol_failure
    call .Lshared_install
    cmp rax,-4095
    jae execution_failure
    mov rbx,rax
    lea rsi,[rbx+RESULT]
    mov edx,128
normal_write:
    mov edi,1
    mov eax,1
    syscall
    cmp rax,-4
    je normal_write
    test rax,rax
    jle execution_failure
    cmp rax,rdx
    ja execution_failure
    add rsi,rax
    sub rdx,rax
    jnz normal_write
    mov rdi,rbx
    call .Lshared_release
    test rax,rax
    jnz execution_failure
    jmp normal_read
normal_exit:
    xor edi,edi
    jmp exit_process
protocol_failure:
    mov edi,64
    jmp exit_process
execution_failure:
    mov edi,71
exit_process:
    mov eax,231
    syscall
    ud2

/* SysV: no arguments. Return an opaque mapping or a raw negative mmap errno.
 * The caller owns a returned mapping even when its semantic record is failed.
 */
.org 0x200
shared_install:
.Lshared_install:
    push rbp
    push rbx
    push r12
    push r13
    push r14
    push r15
    sub rsp,8
    xor edi,edi
    mov esi,MEMORY
    mov edx,3
    mov r10d,34
    mov r8,-1
    xor r9d,r9d
    mov eax,9
    syscall
    cmp rax,-4095
    jae install_return
    mov r12,rax
    movabs rax,MAGIC
    mov [r12+COOKIE],rax
    mov [r12+RESULT],rax
    mov dword ptr [r12+RESULT+8],1
    mov dword ptr [r12+RESULT+52],-1
    mov dword ptr [r12+RESULT+76],-1
    mov qword ptr [r12+RESULT+88],-4096
    mov qword ptr [r12+RESULT+96],-4096
    mov qword ptr [r12+RESULT+104],-4096
    mov qword ptr [r12+RESULT+112],-4096
    mov eax,1
    lock xadd qword ptr [rip+call_count],rax
    inc rax
    jz execution_failure
    mov [r12+528],rax
    call shared_once
    mov eax,[rip+cache_value]
    mov [r12+512],eax
    mov eax,[rip+cache_errno]
    mov [r12+516],eax
    mov rax,[rip+set_attempts]
    mov [r12+520],rax
    /* The frozen private body requires entry rsp%16=0. Its existing -8/call
     * bridge then preserves the exact native proc parser call alignment. */
    sub rsp,8
    call install_body
    add rsp,8
    mov eax,[r12+512]
    mov [r12+RESULT+24],eax
    mov eax,[r12+516]
    mov [r12+RESULT+28],eax
    mov rax,[r12+528]
    mov [r12+RESULT+32],rax
    mov rax,[r12+520]
    mov [r12+RESULT+40],rax
    mov eax,[r12+536]
    mov [r12+RESULT+48],eax
    mov rax,[rip+wait_attempts]
    mov [r12+RESULT+120],rax
    mov rax,r12
install_return:
    add rsp,8
    pop r15
    pop r14
    pop r13
    pop r12
    pop rbx
    pop rbp
    ret

/* Once states: INCOMPLETE=3, RUNNING=1, COMPLETE=0, QUEUED=4.
 * A failed SET still completes the Once; cache_value separately records it.
 * No owner reinitialization API exists. The single image state survives all
 * calls and is copied normally across fork, just like the retained static.
 */
.org 0x400
shared_once:
    mov eax,[rip+once_word]
once_loop:
    test eax,eax
    jz once_done
    mov edx,eax
    and edx,3
    cmp edx,3
    je once_claim
    cmp edx,1
    jne execution_failure
    test eax,4
    jnz once_wait
    mov edx,5
    lock cmpxchg [rip+once_word],edx
    jne once_loop
    mov eax,5
once_wait:
    mov edx,eax
once_wait_retry:
    cmp [rip+once_word],edx
    jne once_reload
    lock inc qword ptr [rip+wait_attempts]
    lea rdi,[rip+once_word]
    mov esi,137 /* FUTEX_WAIT_BITSET | FUTEX_PRIVATE_FLAG */
    xor r10d,r10d
    xor r8d,r8d
    mov r9d,-1
    mov eax,202
    syscall
    cmp rax,-4
    je once_wait_retry
once_reload:
    mov eax,[rip+once_word]
    jmp once_loop
once_claim:
    mov edx,eax
    and edx,4
    or edx,1
    lock cmpxchg [rip+once_word],edx
    jne once_loop
    mov eax,39
    syscall
    mov esi,eax /* exact retained Some(getpid()) PR_SET argument */
    mov edi,36
    xor edx,edx
    xor r10d,r10d
    xor r8d,r8d
    lock inc qword ptr [rip+set_attempts]
    mov eax,157
    syscall
    test rax,rax
    js once_set_failed
    mov dword ptr [rip+cache_value],1
    jmp once_publish
once_set_failed:
    neg eax
    mov [rip+cache_errno],eax
    mov dword ptr [rip+cache_value],2
once_publish:
    xor eax,eax
    xchg [rip+once_word],eax /* release cache fields before readers observe 0 */
    test eax,4
    jz once_done
    lea rdi,[rip+once_word]
    mov esi,129 /* FUTEX_WAKE | FUTEX_PRIVATE_FLAG */
    mov edx,0x7fffffff
    xor r10d,r10d
    xor r8d,r8d
    xor r9d,r9d
    mov eax,202
    syscall /* original futex_wake_all ignores a returned error */
once_done:
    ret

/* SysV: copy a complete 128-byte result into a valid caller-owned buffer.
 * Opaque handles and destination storage obey the unsafe C ABI preconditions.
 */
.org 0x600
shared_snapshot:
    test rdi,rdi
    jz invalid_handle
    test rsi,rsi
    jz invalid_handle
    movabs rax,MAGIC
    cmp [rdi+COOKIE],rax
    jne invalid_handle
    mov rdx,rsi
    lea rsi,[rdi+RESULT]
    mov rdi,rdx
    mov ecx,16
    rep movsq
    xor eax,eax
    ret
invalid_handle:
    mov rax,-22
    ret

/* On actual munmap refusal the exclusive live result remains owned. */
.org 0x700
shared_release:
.Lshared_release:
    test rdi,rdi
    jz invalid_handle
    movabs rax,MAGIC
    cmp [rdi+COOKIE],rax
    jne invalid_handle
    mov esi,MEMORY
    mov eax,11
    syscall
    ret
