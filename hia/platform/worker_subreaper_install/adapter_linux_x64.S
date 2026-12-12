.ifndef PRESERVE_CONSTRUCTION_ERRNO
.set PRESERVE_CONSTRUCTION_ERRNO,0
.endif
/* Independent reference for the continuous private native install owner.
 * The embedded proc reader retains its bounded read and complete parser. The
 * exact publish-return and checked File-close patches are fenced by build.
 */
.intel_syntax noprefix
.text
.globl _start
.set MEMORY, 1114112
.set READER_RECORD, 256
.set CACHE, 512
.set CACHE_ERRNO, 516
.set SET_ATTEMPTS, 520
.set REQUESTS, 528
.set OWN_PID, 536
.set QUALIFIED_ENTRY, 540
.set COMMAND, 544
.set RESULT, 768
.set SUBREAPER, 1024
.set WAITINFO, 1088
.set STATBUF, 1280
.set FILTER_META, 1504
.set FILTER_CODE, 1536
.set ABORT_ACTION, 1600
.set ABORT_SET, 1632
/* Embedded reader starts at image 4096. Its public .text starts at +176,
 * and the already-private PID formatting entry is .text + 0xca.
 * Relative to this adapter's .text (image +176): 4096 + 0xca.
 */
.set reader_entry, .Lstart + 4298
_start:
.Lstart:
    xor ebp,ebp
    jmp initialize
qualification_entry:
    mov ebp,1
initialize:
    cmp qword ptr [rsp],1
    jne protocol_failure
    xor edi,edi
    mov esi,MEMORY
    mov edx,3
    mov r10d,34
    mov r8,-1
    xor r9d,r9d
    mov eax,9
    syscall
    cmp rax,-4095
    jae internal_failure
    mov r12,rax
    mov [r12+QUALIFIED_ENTRY],ebp
request:
    xor edi,edi
    lea rsi,[r12+COMMAND]
    mov edx,1
    xor eax,eax
    syscall
    cmp rax,-4
    je request
    test rax,rax
    js internal_failure
    jz normal_exit
    cmp rax,1
    jne internal_failure
    inc qword ptr [r12+REQUESTS]
    jz internal_failure
    lea rdi,[r12+RESULT]
    xor eax,eax
    mov ecx,16
    rep stosq
    movabs rax,0x3130303042555357 /* WSUB0001 */
    mov [r12+RESULT],rax
    movzx eax,byte ptr [r12+COMMAND]
    mov [r12+RESULT+8],eax
    mov dword ptr [r12+RESULT+52],-1
    mov dword ptr [r12+RESULT+76],-1
    mov qword ptr [r12+RESULT+88],-4096
    mov qword ptr [r12+RESULT+96],-4096
    mov qword ptr [r12+RESULT+104],-4096
    mov qword ptr [r12+RESULT+112],-4096
    cmp eax,1
    je install
    cmp dword ptr [r12+QUALIFIED_ENTRY],1
    jne protocol_failure
    cmp eax,2
    je clear_property
    cmp eax,3
    je enable_property
    cmp eax,4
    je invalid_name
    cmp eax,5
    je valid_name
    cmp eax,6
    je late_close_eio
    cmp eax,7
    je late_close_ebadf
    cmp eax,8
    je late_close_eintr
    cmp eax,9
    je late_getfd_ebadf
    cmp eax,10
    je late_getfd_eio
    cmp eax,11
    je late_getfd_eintr
    jmp protocol_failure
install:
    mov eax,[r12+CACHE]
    test eax,eax
    jz install_once
    cmp eax,1
    je query_property
    cmp eax,2
    je cached_failure
    jmp internal_failure
install_once:
    mov eax,39
    syscall
    mov [r12+OWN_PID],eax
    mov esi,eax /* rustix passes Some(getpid()) as the raw nonzero PID. */
    mov edi,36 /* PR_SET_CHILD_SUBREAPER */
    xor edx,edx
    xor r10d,r10d
    xor r8d,r8d
    inc qword ptr [r12+SET_ATTEMPTS]
    mov eax,157
    syscall
    test rax,rax
    js cache_failure
    mov dword ptr [r12+CACHE],1
    jmp query_property
cache_failure:
    neg eax
    mov [r12+CACHE_ERRNO],eax
    mov dword ptr [r12+CACHE],2
cached_failure:
    mov dword ptr [r12+RESULT+16],1
    mov eax,[r12+CACHE_ERRNO]
    jmp failure_detail
query_property:
    mov edi,37 /* PR_GET_CHILD_SUBREAPER */
    lea rsi,[r12+SUBREAPER]
    mov dword ptr [rsi],0
    xor edx,edx
    xor r10d,r10d
    xor r8d,r8d
    mov eax,157
    syscall
    test rax,rax
    js query_failure
    mov eax,[r12+SUBREAPER]
    mov [r12+RESULT+52],eax
    test eax,eax
    jz disabled_failure
    mov eax,39
    syscall
    mov [r12+OWN_PID],eax
    mov [r12],eax
    lea rdi,[r12+READER_RECORD]
    xor eax,eax
    mov ecx,8
    rep stosq
    movabs rax,0x313030304f495057 /* WPIO0001 */
    mov [r12+READER_RECORD],rax
    mov qword ptr [r12+READER_RECORD+56],-4096
    /* The old adapter's private entry requires rsp % 16 == 0 so that its
     * unchanged parser call retains the stock System V f0 convention. */
    sub rsp,8
    call reader_entry
    add rsp,8
    mov eax,[r12+READER_RECORD+8]
    mov [r12+RESULT+76],eax
    mov edx,[r12+READER_RECORD+12]
    mov [r12+RESULT+80],edx
    mov rcx,[r12+READER_RECORD+56]
    mov [r12+RESULT+88],rcx
    test eax,eax
    jnz identity_failure
    mov rax,[r12+READER_RECORD+32]
    mov [r12+RESULT+56],rax
    mov rax,[r12+READER_RECORD+40]
    mov [r12+RESULT+64],rax
    mov eax,[r12+READER_RECORD+48]
    mov [r12+RESULT+72],eax
open_tasks:
    mov edi,-100
    lea rsi,[rip+task_path]
    mov edx,0x90800 /* O_RDONLY | O_NONBLOCK | O_DIRECTORY | O_CLOEXEC */
    xor r10d,r10d
    mov eax,257
    syscall
    test rax,rax
    js tasks_failure
    mov r13,rax
    lea rdi,[r12+STATBUF]
    xor eax,eax
    mov ecx,18
    rep stosq
    mov edi,r13d
    lea rsi,[r12+STATBUF]
    mov eax,5 /* libc opendir's actual Linux x86-64 fstat. */
    syscall
    test rax,rax
    js task_stat_failure
    mov eax,[r12+STATBUF+24]
    and eax,0xf000
    cmp eax,0x4000
    jne not_directory
    call close_tasks
    test rax,rax
    jz directory_drop_accepted
    cmp rax,-4
    jne directory_drop_failure
directory_drop_accepted:
    mov edi,[r12+OWN_PID]
    xor esi,esi
    mov eax,434 /* pidfd_open(self, flags=0) */
    syscall
    test rax,rax
    js pidfd_failure
    mov r13,rax
    lea rdi,[r12+WAITINFO]
    xor eax,eax
    mov ecx,16
    rep stosq
    mov edi,3 /* P_PIDFD */
    mov esi,r13d
    lea rdx,[r12+WAITINFO]
    mov r10d,0x1000005 /* WEXITED | WNOHANG | WNOWAIT */
    xor r8d,r8d
    mov eax,247
    syscall
    mov [r12+RESULT+112],rax
    mov edi,r13d
    call checked_file_close /* Actual OwnedFd debug guard precedes close. */
    syscall
    mov [r12+RESULT+104],rax
    mov rax,[r12+RESULT+112]
    cmp rax,-10 /* Only actual ECHILD establishes this capability probe. */
    jne wait_failure
    mov dword ptr [r12+RESULT+16],8
    jmp publish
query_failure:
    mov dword ptr [r12+RESULT+16],2
    neg eax
    jmp failure_detail
disabled_failure:
    mov dword ptr [r12+RESULT+16],3
    xor eax,eax
    jmp failure_detail
identity_failure:
    mov dword ptr [r12+RESULT+16],4
    mov eax,edx
    jmp failure_detail
tasks_failure:
    mov dword ptr [r12+RESULT+16],5
    neg eax
    jmp failure_detail
task_stat_failure:
    neg eax
    mov [r12+RESULT+20],eax
    jmp task_creation_cleanup
not_directory:
    mov dword ptr [r12+RESULT+20],20
task_creation_cleanup:
    call close_tasks
    /* Select the reviewed libc construction-error contract. Cleanup status
     * remains independently recorded; every call and kernel offset is fixed. */
.if PRESERVE_CONSTRUCTION_ERRNO
    .fill 15,1,0x90
.else
    test rax,rax
    jns task_creation_errno
    neg eax
    mov [r12+RESULT+20],eax
.endif
task_creation_errno:
    mov eax,[r12+RESULT+20]
    mov dword ptr [r12+RESULT+16],5
    jmp failure_detail
pidfd_failure:
    mov dword ptr [r12+RESULT+16],6
    neg eax
    jmp failure_detail
wait_failure:
    mov dword ptr [r12+RESULT+16],7
    test rax,rax
    jns unexpected_wait_success
    neg eax
    jmp failure_detail
unexpected_wait_success:
    xor eax,eax
failure_detail:
    mov [r12+RESULT+20],eax
    mov dword ptr [r12+RESULT+12],1
    jmp publish
close_tasks:
    mov edi,r13d
    mov eax,3
    syscall
    mov [r12+RESULT+96],rax
    ret
clear_property:
    xor esi,esi
    jmp control_property
enable_property:
    mov esi,1
control_property:
    mov dword ptr [r12+RESULT+16],9
    mov edi,36
    xor edx,edx
    xor r10d,r10d
    xor r8d,r8d
    mov eax,157
    syscall
    test rax,rax
    js control_failure
    mov edi,37
    lea rsi,[r12+SUBREAPER]
    mov dword ptr [rsi],0
    xor edx,edx
    xor r10d,r10d
    xor r8d,r8d
    mov eax,157
    syscall
    test rax,rax
    js control_failure
    mov eax,[r12+SUBREAPER]
    mov [r12+RESULT+52],eax
    jmp publish
control_failure:
    neg eax
    jmp failure_detail
invalid_name:
    lea rsi,[rip+invalid_comm]
    jmp control_name
valid_name:
    lea rsi,[rip+valid_comm]
control_name:
    mov dword ptr [r12+RESULT+16],10
    mov edi,15 /* Qualification-only actual PR_SET_NAME. */
    xor edx,edx
    xor r10d,r10d
    xor r8d,r8d
    mov eax,157
    syscall
    test rax,rax
    js control_failure
    jmp publish
late_close_eio:
    mov edx,0x50005
    jmp late_close_filter
late_close_ebadf:
    mov edx,0x50009
    jmp late_close_filter
late_close_eintr:
    mov edx,0x50004
late_close_filter:
    mov qword ptr [r12+FILTER_CODE],0x20 /* load syscall number */
    movabs rax,0x0000000301000015 /* jeq close, else allow */
    mov [r12+FILTER_CODE+8],rax
    mov dword ptr [r12+FILTER_CODE+16],6
    mov [r12+FILTER_CODE+20],edx
    movabs rax,0x7fff000000000006
    mov [r12+FILTER_CODE+24],rax
    mov word ptr [r12+FILTER_META],4
    jmp late_filter_install
late_getfd_ebadf:
    mov edx,0x50009
    jmp late_getfd_filter
late_getfd_eio:
    mov edx,0x50005
    jmp late_getfd_filter
late_getfd_eintr:
    mov edx,0x50004
late_getfd_filter:
    mov qword ptr [r12+FILTER_CODE],0x20
    movabs rax,0x0000004803000015 /* jeq fcntl, otherwise allow */
    mov [r12+FILTER_CODE+8],rax
    movabs rax,0x0000001800000020 /* load args[1], the fcntl command */
    mov [r12+FILTER_CODE+16],rax
    movabs rax,0x0000000101000015 /* jeq F_GETFD, otherwise allow */
    mov [r12+FILTER_CODE+24],rax
    mov dword ptr [r12+FILTER_CODE+32],6
    mov [r12+FILTER_CODE+36],edx
    movabs rax,0x7fff000000000006
    mov [r12+FILTER_CODE+40],rax
    mov word ptr [r12+FILTER_META],6
late_filter_install:
    mov dword ptr [r12+RESULT+16],11
    lea rax,[r12+FILTER_CODE]
    mov [r12+FILTER_META+8],rax
    mov edi,38 /* PR_SET_NO_NEW_PRIVS in this owned fixture process only. */
    mov esi,1
    xor edx,edx
    xor r10d,r10d
    xor r8d,r8d
    mov eax,157
    syscall
    test rax,rax
    js control_failure
    mov edi,22 /* PR_SET_SECCOMP / SECCOMP_MODE_FILTER */
    mov esi,2
    lea rdx,[r12+FILTER_META]
    xor r10d,r10d
    xor r8d,r8d
    mov eax,157
    syscall
    test rax,rax
    js control_failure
publish:
    mov eax,[r12+CACHE]
    mov [r12+RESULT+24],eax
    mov eax,[r12+CACHE_ERRNO]
    mov [r12+RESULT+28],eax
    mov rax,[r12+REQUESTS]
    mov [r12+RESULT+32],rax
    mov rax,[r12+SET_ATTEMPTS]
    mov [r12+RESULT+40],rax
    mov eax,[r12+OWN_PID]
    mov [r12+RESULT+48],eax
    xor r14d,r14d
write_result:
    mov edi,1
    lea rsi,[r12+RESULT+r14]
    mov edx,128
    sub rdx,r14
    mov eax,1
    syscall
    cmp rax,-4
    je write_result
    test rax,rax
    jle internal_failure
    add r14,rax
    cmp r14,128
    jb write_result
    ja internal_failure
    jmp request
normal_exit:
    xor edi,edi
    jmp exit_process
protocol_failure:
    mov edi,64
    jmp exit_process
directory_drop_failure:
    mov edi,101 /* Retained DirStream::drop panics except success/EINTR. */
    jmp exit_process
internal_failure:
    mov edi,71
exit_process:
    mov eax,60
    syscall
    ud2
/* Stable private target for the derived reader's five-byte mov-eax-3 patch.
 * Its caller supplied the held FD in edi. Preserve all callee-saved registers
 * and return eax=SYS_close, so the original close/store/ret remain verbatim.
 * The exact retained Rust debug profile checks File and OwnedFd, while its
 * precompiled DirStream path does not perform this call. Failed opendir
 * construction also never owns an OwnedFd. Neither directory path calls here.
 */
.org 0xc00
checked_file_close:
    mov esi,1 /* F_GETFD, no EINTR retry in the retained debug guard. */
    mov eax,72
    syscall
    cmp rax,-9
    je io_safety_abort
    mov eax,3
    ret
io_safety_abort:
    /* libc abort resets/unblocks SIGABRT. Signal only this actual process and
     * thread, never an input PID; if signaling is denied, remain fatal. */
    mov edi,6
    lea rsi,[r12+ABORT_ACTION] /* zeroed kernel sigaction: SIG_DFL */
    xor edx,edx
    mov r10d,8
    mov eax,13 /* rt_sigaction */
    syscall
    mov qword ptr [r12+ABORT_SET],32
    mov edi,1 /* SIG_UNBLOCK */
    lea rsi,[r12+ABORT_SET]
    xor edx,edx
    mov r10d,8
    mov eax,14 /* rt_sigprocmask */
    syscall
    mov eax,39
    syscall
    mov r13d,eax
    mov eax,186
    syscall
    mov esi,eax
    mov edi,r13d
    mov edx,6
    mov eax,234 /* tgkill(self, actual tid, SIGABRT) */
    syscall
    mov edi,134
    mov eax,231
    syscall
    ud2
task_path:
    .asciz "/proc/self/task"
invalid_comm:
    .byte 0x77,0x29,0x20,0xff,0
    .zero 11
valid_comm:
    .asciz "w) valid"
    .zero 7
