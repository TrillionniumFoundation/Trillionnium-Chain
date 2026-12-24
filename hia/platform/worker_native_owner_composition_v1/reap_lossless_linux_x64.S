/* Complete descendant_owner::reap control flow. All process observations and
 * wait operations are acquired here, never supplied by the caller. The held
 * unreaped leader pins group ownership; only classified children get pidfds.
 * The embedded original proc reader and snapshot image retain their bodies.
 */
.intel_syntax noprefix
.text
.globl _start
.set MEMORY, 1114112
.set OWN, 512
.set GROUP, 516
.set DEADLINE, 520
.set LEADER, 528
.set BEFORE, 552
.set SNAPSHOT, 576
.set INDEX, 584
.set FOUND, 592
.set LEADER_EXITED, 596
.set PIDFD, 600
.set CATEGORY, 604
.set DETAIL, 608
.set STAGE, 612
.set CLOCK, 616
.set SLEEP, 632
.set REMAIN, 648
.set SCANS, 672
.set RETRIES, 680
.set READS, 688
.set OPENS, 696
.set REAPED, 704
.set WAITS, 712
.set LAST_CLOCK, 720
.set COOKIE, 728
.set RESULT, 768
.set ABORT_ACTION, 1024
.set ABORT_SET, 1056
.set WAITINFO, 1088
.set reader_entry, .Lstart + 16384 + 0xCA
.set snapshot_entry, .Lstart + 65536 + 0x90B
.set snapshot_release, .Lstart + 65536 + 0x95C
_start:
.Lstart:
    cmp qword ptr [rsp],1
    jne protocol_failure
    sub rsp,32
normal_request:
    xor r14d,r14d
normal_read:
    xor edi,edi
    lea rsi,[rsp+r14]
    mov edx,13
    sub rdx,r14
    xor eax,eax
    syscall
    cmp rax,-4
    je normal_read
    test rax,rax
    js execution_failure
    jz normal_eof
    add r14,rax
    cmp r14,13
    jb normal_read
    ja execution_failure
    cmp byte ptr [rsp],1
    jne protocol_failure
    mov edi,[rsp+1]
    test edi,edi
    jz protocol_failure
    cmp edi,0x7fffffff
    ja protocol_failure
    mov rsi,[rsp+5]
    call borrowed_reap
    mov r12,rax
    lea rsi,[r12+RESULT]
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
    mov rdi,r12
    call borrowed_release
    jmp normal_request
normal_eof:
    test r14,r14
    jnz protocol_failure
    xor edi,edi
    jmp exit_process

/* Called once per retained original reap invocation. A successful retry starts
 * reap_one_complete_scan again, including its actual initial leader read. */
reap_body:
    sub rsp,8
restart:
    mov qword ptr [r12+CATEGORY],0
    mov dword ptr [r12+STAGE],1
    inc qword ptr [r12+SCANS]
    jz execution_failure
    mov eax,39
    syscall
    mov [r12+OWN],eax
    mov edi,[r12+GROUP]
    call read_identity
    cmp dword ptr [r12+CATEGORY],0
    jne scan_error
    cmp dword ptr [r12+256+8],1
    je leader_missing
    mov eax,[r12+256+32]
    cmp eax,[r12+GROUP]
    jne leader_ownership
    mov eax,[r12+256+36]
    cmp eax,[r12+OWN]
    jne leader_ownership
    mov eax,[r12+256+40]
    cmp eax,[r12+GROUP]
    jne leader_ownership
    mov rax,[r12+256+32]
    mov [r12+LEADER],rax
    mov rax,[r12+256+40]
    mov [r12+LEADER+8],rax
    mov eax,[r12+256+48]
    mov [r12+LEADER+16],eax
next_scan:
    mov dword ptr [r12+STAGE],2
    call check_deadline
    test eax,eax
    jnz deadline_error
    mov edi,[r12+GROUP]
    call read_identity
    cmp dword ptr [r12+CATEGORY],0
    jne scan_error
    cmp dword ptr [r12+256+8],1
    je leader_pin_missing
    mov rax,[r12+256+32]
    cmp rax,[r12+LEADER]
    jne leader_changed
    mov rax,[r12+256+40]
    cmp rax,[r12+LEADER+8]
    jne leader_changed
    mov eax,[r12+256+48]
    cmp eax,[r12+LEADER+16]
    jne leader_changed
    mov dword ptr [r12+STAGE],3
    call clear_waitinfo
    mov edi,1 /* P_PID: leader must remain unreaped. */
    mov esi,[r12+GROUP]
    lea rdx,[r12+WAITINFO]
    mov r10d,0x1000005 /* WEXITED | WNOHANG | WNOWAIT */
    xor r8d,r8d
    mov eax,247
    inc qword ptr [r12+WAITS]
    syscall
    cmp rax,-4
    je next_scan
    test rax,rax
    js typed_error
    xor eax,eax
    cmp dword ptr [r12+WAITINFO+16],0
    setne al
    mov [r12+LEADER_EXITED],eax
    mov dword ptr [r12+STAGE],4
    mov rdi,[r12+DEADLINE]
    call snapshot_entry
    test rax,rax
    jz execution_failure
    mov [r12+SNAPSHOT],rax
    mov edx,[rax+256+12]
    test edx,edx
    jnz snapshot_error
    mov edx,[rax+256+24]
    mov [r12+FOUND],edx
    mov qword ptr [r12+INDEX],0
next_child:
    mov rax,[r12+SNAPSHOT]
    mov rcx,[r12+INDEX]
    cmp rcx,[rax+136]
    je children_finished
    ja execution_failure
    mov dword ptr [r12+STAGE],5
    call check_deadline
    test eax,eax
    jnz deadline_error
    mov rax,[r12+SNAPSHOT]
    mov rax,[rax+120]
    mov rcx,[r12+INDEX]
    mov edi,[rax+rcx*4]
    inc qword ptr [r12+INDEX]
    cmp edi,[r12+GROUP]
    je next_child
    mov [r12+BEFORE],edi
    call read_identity
    cmp dword ptr [r12+CATEGORY],0
    jne scan_error
    cmp dword ptr [r12+256+8],1
    je next_child
    mov eax,[r12+256+32]
    cmp eax,[r12+BEFORE]
    jne next_child
    mov eax,[r12+256+36]
    cmp eax,[r12+OWN]
    jne next_child
    mov eax,[r12+256+40]
    cmp eax,[r12+GROUP]
    jne next_child
    mov dword ptr [r12+FOUND],1
    mov rax,[r12+256+32]
    mov [r12+BEFORE],rax
    mov rax,[r12+256+40]
    mov [r12+BEFORE+8],rax
    mov eax,[r12+256+48]
    mov [r12+BEFORE+16],eax
    mov edi,[r12+BEFORE]
    cmp edi,0x7fffffff
    ja child_overflow
    test edi,edi
    jz child_zero
    mov dword ptr [r12+STAGE],6
    xor esi,esi
    mov eax,434 /* Actual pidfd_open of this classified child only. */
    syscall
    cmp rax,-3
    je child_pidfd_srch
    test rax,rax
    js typed_error
    mov [r12+PIDFD],eax
    inc qword ptr [r12+OPENS]
    mov dword ptr [r12+STAGE],7
    mov edi,[r12+BEFORE]
    call read_identity
    cmp dword ptr [r12+CATEGORY],0
    jne owned_fd_error
    cmp dword ptr [r12+256+8],0
    jne adopted_changed
    mov rax,[r12+256+32]
    cmp rax,[r12+BEFORE]
    jne adopted_changed
    mov rax,[r12+256+40]
    cmp rax,[r12+BEFORE+8]
    jne adopted_changed
    mov eax,[r12+256+48]
    cmp eax,[r12+BEFORE+16]
    jne adopted_changed
    mov dword ptr [r12+STAGE],8
    call clear_waitinfo
    mov edi,3 /* P_PIDFD. Never wait(-1), never consume a foreign group. */
    mov esi,[r12+PIDFD]
    lea rdx,[r12+WAITINFO]
    mov r10d,5 /* WEXITED | WNOHANG, consuming only actual child status. */
    xor r8d,r8d
    mov eax,247
    inc qword ptr [r12+WAITS]
    syscall
    test rax,rax
    jz child_wait_ok
    cmp rax,-4
    je child_close
    neg eax
    mov [r12+DETAIL],eax
    mov dword ptr [r12+CATEGORY],2
    jmp owned_fd_error
child_wait_ok:
    cmp dword ptr [r12+WAITINFO+16],0
    je child_close
    inc qword ptr [r12+REAPED]
child_close:
    call close_pidfd
    jmp next_child
owned_fd_error:
    call close_pidfd
    jmp scan_error
child_pidfd_srch:
    mov edi,[r12+BEFORE]
    call read_identity
    cmp dword ptr [r12+CATEGORY],0
    jne scan_error
    cmp dword ptr [r12+256+8],1
    je next_child /* found stays true; only another complete scan may finish. */
    mov rax,-3
    jmp typed_error
children_finished:
    call release_snapshot
    mov dword ptr [r12+STAGE],9
    call check_deadline
    test eax,eax
    jnz deadline_error
    cmp dword ptr [r12+LEADER_EXITED],0
    je pause_scan
    cmp dword ptr [r12+FOUND],0
    je finished
pause_scan:
    call bounded_sleep
    jmp next_scan

/* Preserve the original distinction between std::io ESRCH (proc race) and
 * rustix ESRCH (pidfd/wait failure). Only the former and ParseIntError retry. */
scan_error:
    call release_snapshot
    cmp dword ptr [r12+CATEGORY],3
    je retry_clock
    cmp dword ptr [r12+CATEGORY],1
    jne finished
    cmp dword ptr [r12+DETAIL],3
    jne finished
retry_clock:
    call check_deadline
    test eax,eax
    jnz finished
    inc qword ptr [r12+RETRIES]
    call bounded_sleep
    jmp restart
finished:
    call build_record
    add rsp,8
    ret

leader_missing:
    mov ecx,16
    jmp context_error
leader_ownership:
    mov ecx,17
    jmp context_error
leader_pin_missing:
    mov ecx,18
    jmp context_error
leader_changed:
    mov ecx,19
    jmp context_error
adopted_changed:
    mov dword ptr [r12+CATEGORY],5
    mov dword ptr [r12+DETAIL],20
    jmp owned_fd_error
child_zero:
    mov ecx,21
context_error:
    mov dword ptr [r12+CATEGORY],5
    mov [r12+DETAIL],ecx
    jmp scan_error
child_overflow:
    mov dword ptr [r12+CATEGORY],10
    mov dword ptr [r12+DETAIL],0
    jmp scan_error
deadline_error:
    mov dword ptr [r12+CATEGORY],7
    mov dword ptr [r12+DETAIL],0
    jmp scan_error
typed_error:
    neg eax
    mov dword ptr [r12+CATEGORY],2
    mov [r12+DETAIL],eax
    jmp scan_error
snapshot_error:
    /* Preserve the exact failed children buffer before the existing snapshot
     * release. This is error transport only; no process observation is added. */
    cmp edx,5
    jne snapshot_error_classify
    push rax
    mov rdi,r12
    mov rsi,rax
    call preserve_snapshot_utf8
    pop rax
snapshot_error_classify:
    mov ecx,[rax+256+20]
    mov [r12+DETAIL],ecx
    mov eax,1
    cmp edx,1
    je snapshot_classified
    mov eax,7
    cmp edx,2
    je snapshot_classified
    mov eax,8
    cmp edx,3
    je snapshot_classified
    mov eax,9
    cmp edx,4
    je snapshot_classified
    mov eax,4
    cmp edx,5
    je snapshot_classified
    mov eax,3
    cmp edx,8
    jbe snapshot_classified
    mov eax,6
    cmp edx,9
    jne execution_failure
snapshot_classified:
    mov [r12+CATEGORY],eax
    jmp scan_error

/* r12 remains the owning allocation; private reader call has its historical
 * stack convention. It consumes only the PID, and privately acquires procfs. */
read_identity:
    mov [r12],edi
    inc qword ptr [r12+READS]
    lea rdi,[r12+256]
    xor eax,eax
    mov ecx,8
    rep stosq
    movabs rax,0x313030304f495057
    mov [r12+256],rax
    mov qword ptr [r12+256+56],-4096
    call reader_entry
    mov eax,[r12+256+8]
    cmp eax,1
    jbe identity_return
    mov edx,[r12+256+12]
    mov [r12+DETAIL],edx
    cmp eax,2
    je identity_io
    cmp eax,4
    je identity_limit
    cmp eax,3
    jne execution_failure
    cmp edx,1
    je identity_utf8
    cmp edx,4
    jb identity_context
    cmp edx,6
    jbe identity_number
identity_context:
    mov eax,5
    jmp identity_error
identity_number:
    mov eax,3
    jmp identity_error
identity_utf8:
    mov eax,4
    jmp identity_error
identity_limit:
    mov eax,6
    jmp identity_error
identity_io:
    mov eax,1
identity_error:
    mov [r12+CATEGORY],eax
identity_return:
    ret
release_snapshot:
    mov rdi,[r12+SNAPSHOT]
    test rdi,rdi
    jz release_snapshot_return
    mov qword ptr [r12+SNAPSHOT],0
    sub rsp,8
    call snapshot_release
    add rsp,8
release_snapshot_return:
    ret
close_pidfd:
    mov edi,[r12+PIDFD]
    sub rsp,8
    call checked_file_close
    add rsp,8
    syscall /* Actual close once; original OwnedFd drop ignores its errno. */
    mov dword ptr [r12+PIDFD],-1
    ret
clear_waitinfo:
    lea rdi,[r12+WAITINFO]
    xor eax,eax
    mov ecx,16
    rep stosq
    ret
monotonic:
    mov edi,1
    lea rsi,[r12+CLOCK]
    mov eax,228
    syscall
    test rax,rax
    js clock_failure
    mov rax,[r12+CLOCK]
    mov rcx,1000000000
    mul rcx
    test rdx,rdx
    jnz execution_failure
    add rax,[r12+CLOCK+8]
    jc execution_failure
    mov [r12+LAST_CLOCK],rax
    ret
check_deadline:
    sub rsp,8
    call monotonic
    add rsp,8
    cmp rax,[r12+DEADLINE]
    setae al
    movzx eax,al
    ret
bounded_sleep:
    sub rsp,8
    call monotonic
    mov rdx,[r12+DEADLINE]
    cmp rax,rdx
    jae sleep_done
    sub rdx,rax
    cmp rdx,1000000
    jbe sleep_duration
    mov edx,1000000
sleep_duration:
    mov qword ptr [r12+SLEEP],0
    mov [r12+SLEEP+8],rdx
sleep_again:
    lea rdi,[r12+SLEEP]
    lea rsi,[r12+REMAIN]
    mov eax,35 /* nanosleep, real EINTR remaining-time semantics. */
    syscall
    test rax,rax
    jz sleep_done
    cmp rax,-4
    jne clock_failure
    mov rax,[r12+REMAIN]
    mov [r12+SLEEP],rax
    mov rax,[r12+REMAIN+8]
    mov [r12+SLEEP+8],rax
    jmp sleep_again
sleep_done:
    add rsp,8
    ret
build_record:
    lea rdi,[r12+RESULT]
    xor eax,eax
    mov ecx,16
    rep stosq
    movabs rax,0x3130303050524457 /* WDRP0001, private observation namespace. */
    mov [r12+RESULT],rax
    mov rax,[r12+CATEGORY]
    mov [r12+RESULT+8],rax
    mov eax,[r12+STAGE]
    mov [r12+RESULT+16],eax
    mov eax,[r12+GROUP]
    mov [r12+RESULT+20],eax
    mov eax,[r12+OWN]
    mov [r12+RESULT+24],eax
    mov rax,[r12+DEADLINE]
    mov [r12+RESULT+32],rax
    mov rax,[r12+LAST_CLOCK]
    mov [r12+RESULT+40],rax
    mov rax,[r12+SCANS]
    mov [r12+RESULT+48],rax
    mov rax,[r12+RETRIES]
    mov [r12+RESULT+56],rax
    mov rax,[r12+READS]
    mov [r12+RESULT+64],rax
    mov rax,[r12+OPENS]
    mov [r12+RESULT+72],rax
    mov rax,[r12+REAPED]
    mov [r12+RESULT+80],rax
    mov rax,[r12+WAITS]
    mov [r12+RESULT+88],rax
    mov rax,[r12+LEADER]
    mov [r12+RESULT+96],rax
    mov rax,[r12+LEADER+8]
    mov [r12+RESULT+104],rax
    mov eax,[r12+LEADER+16]
    mov [r12+RESULT+112],eax
    ret

/* Private callable owner. Pid/absolute deadline are ordinary operation inputs.
 * It creates and releases all working state internally. Returned state owns
 * only its immutable completed record and must be released exactly once. */
.org 0x2000
borrowed_reap:
    push rbx
    push rbp
    push r12
    push r13
    push r14
    push r15
    sub rsp,8
    mov ebx,edi
    mov rbp,rsi
    xor edi,edi
    mov esi,MEMORY
    mov edx,3
    mov r10d,34
    mov r8,-1
    xor r9d,r9d
    mov eax,9
    syscall
    cmp rax,-4095
    jae execution_failure
    mov r12,rax
    mov [r12+GROUP],ebx
    mov [r12+DEADLINE],rbp
    mov dword ptr [r12+PIDFD],-1
    movabs rax,0x313030304e574457 /* WDWN0001 */
    mov [r12+COOKIE],rax
    test ebx,ebx
    jz invalid_borrowed_group
    cmp ebx,0x7fffffff
    ja invalid_borrowed_group
    call reap_body
borrowed_return:
    mov rax,r12
    add rsp,8
    pop r15
    pop r14
    pop r13
    pop r12
    pop rbp
    pop rbx
    ret
invalid_borrowed_group:
    mov dword ptr [r12+CATEGORY],5
    mov dword ptr [r12+DETAIL],21
    call build_record
    jmp borrowed_return
.org 0x2100
borrowed_release:
    movabs rax,0x313030304e574457
    cmp [rdi+COOKIE],rax
    jne execution_failure
    cmp qword ptr [rdi+SNAPSHOT],0
    jne execution_failure
    cmp dword ptr [rdi+PIDFD],-1
    jne execution_failure
    mov qword ptr [rdi+COOKIE],0
    mov esi,MEMORY
    mov eax,11
    syscall
    test rax,rax
    js execution_failure
    ret

/* Same debug-profile File/OwnedFd guard as the retained original owner.
 * The proc reader's exact five-byte close patch calls this stable address. */
.org 0x3000
checked_file_close:
    mov esi,1
    mov eax,72
    syscall
    cmp rax,-9
    je io_safety_abort
    mov eax,3
    ret
io_safety_abort:
    mov edi,6
    lea rsi,[r12+ABORT_ACTION]
    xor edx,edx
    mov r10d,8
    mov eax,13
    syscall
    mov qword ptr [r12+ABORT_SET],32
    mov edi,1
    lea rsi,[r12+ABORT_SET]
    xor edx,edx
    mov r10d,8
    mov eax,14
    syscall
    mov eax,39
    syscall
    mov r13d,eax
    mov eax,186
    syscall
    mov esi,eax
    mov edi,r13d
    mov edx,6
    mov eax,234
    syscall
    mov edi,134
    jmp exit_process
clock_failure:
    mov edi,101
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


/* Private error transport. Both pointers are live allocations owned by this
 * invocation. The complete raw buffer was already read by the native snapshot.
 * The caller passes no new process data and the original snapshot is released
 * at its unchanged point in scan_error. The result is an owned copy from which
 * the Rust boundary can construct the exact public Utf8Error value. */
.org 0x3200
preserve_snapshot_utf8:
    mov rcx,[rsi+72]
    cmp rcx,0x100000
    ja execution_failure
    mov [rdi+256+24],rcx
    add rdi,4096
    add rsi,0x10000
    mov rax,rcx
    rep movsb
    ret
