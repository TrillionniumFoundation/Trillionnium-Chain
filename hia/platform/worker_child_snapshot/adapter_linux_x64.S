.ifndef PRESERVE_CONSTRUCTION_ERRNO
.set PRESERVE_CONSTRUCTION_ERRNO,0
.endif
/* Persistent, actual /proc/self/task snapshot owner. No caller task/child list. */
.intel_syntax noprefix
.text
.globl _start
.set BASE_BYTES, 0x311000
.set PACKET, 0
.set REQUESTS, 16
.set BORROWED, 24
.set DIR_FD, 28
.set FILE_FD, 32
.set DIR_POS, 40
.set DIR_LENGTH, 48
.set NAME_POINTER, 56
.set NAME_LENGTH, 64
.set RAW_LENGTH, 72
.set CHANGED, 80
.set TASK_COUNT, 88
.set MISSING_COUNT, 96
.set READ_COUNT, 104
.set GETDENTS_COUNT, 112
.set SET_POINTER, 120
.set SET_CAPACITY, 128
.set SET_COUNT, 136
.set MERGE_POINTER, 144
.set MERGE_CAPACITY, 152
.set OUTCOME, 160
.set ERROR_STAGE, 164
.set ERROR_DETAIL, 168
.set LAST_CLOCK, 176
.set DIRECTORY_CLOSE, 184
.set FILE_COUNT, 192
.set STATE_COOKIE, 200
.set RESULT, 256
.set RESULT_BYTES, 112
.set TASK_PATH, 512
.set STATBUF, 1024
.set CLOCKBUF, 1280
.set ABORT_ACTION, 1312
.set ABORT_SET, 1344
.set DIR_BYTES, 32768
.set DIR_BUFFER, 4096
.set RAW_BUFFER, 0x10000
.set KERNEL_OUTPUT, 0x111000
.set KERNEL_SCRATCH, 0x211000
.set name_entry, .Lstart + 8192 - 176
.set children_entry, .Lstart + 8192 + 65536 - 176
_start:
.Lstart:
initialize:
    cmp qword ptr [rsp],1
    jne protocol_failure
    call new_state
    mov r12,rax
    jmp request
new_state:
    xor edi,edi
    mov esi,BASE_BYTES
    mov edx,3
    mov r10d,34
    mov r8,-1
    xor r9d,r9d
    mov eax,9
    syscall
    cmp rax,-4095
    jae execution_failure
    movabs rdx,0x31303030504e5357 /* WSNP0001: private owner allocation. */
    mov [rax+STATE_COOKIE],rdx
    ret
request:
    xor r14d,r14d
read_packet:
    xor edi,edi
    lea rsi,[r12+PACKET+r14]
    mov edx,9
    sub rdx,r14
    xor eax,eax
    syscall
    cmp rax,-4
    je read_packet
    test rax,rax
    js execution_failure
    jz eof
    add r14,rax
    cmp r14,9
    jb read_packet
    ja execution_failure
    cmp byte ptr [r12+PACKET],1
    jne protocol_failure
    inc qword ptr [r12+REQUESTS]
    jz execution_failure
    call scan
    jmp publish
scan:
    /* Both normal and borrowed entries call these same instruction bytes.
     * Align the frame before the compiled HIA function calls. */
    sub rsp,8
    mov dword ptr [r12+DIR_FD],-1
    mov dword ptr [r12+FILE_FD],-1
    mov qword ptr [r12+DIR_POS],0
    mov qword ptr [r12+DIR_LENGTH],0
    mov dword ptr [r12+CHANGED],0
    mov qword ptr [r12+TASK_COUNT],0
    mov qword ptr [r12+MISSING_COUNT],0
    mov qword ptr [r12+READ_COUNT],0
    mov qword ptr [r12+GETDENTS_COUNT],0
    mov qword ptr [r12+SET_COUNT],0
    mov qword ptr [r12+OUTCOME],0
    mov dword ptr [r12+ERROR_DETAIL],0
    mov qword ptr [r12+LAST_CLOCK],0
    mov qword ptr [r12+DIRECTORY_CLOSE],-4096
    mov qword ptr [r12+FILE_COUNT],0
    mov edi,-100
    lea rsi,[rip+task_directory]
    mov edx,0x90800
    xor r10d,r10d
    mov eax,257
    syscall
    test rax,rax
    js directory_open_error
    mov [r12+DIR_FD],eax
    lea rdi,[r12+STATBUF]
    xor eax,eax
    mov ecx,18
    rep stosq
    mov edi,[r12+DIR_FD]
    lea rsi,[r12+STATBUF]
    mov eax,5
    syscall
    test rax,rax
    js directory_construct_error
    mov eax,[r12+STATBUF+24]
    and eax,0xf000
    cmp eax,0x4000
    jne directory_not_directory
next_entry:
    mov r14,[r12+DIR_POS]
    cmp r14,[r12+DIR_LENGTH]
    jb buffered_entry
    jne execution_failure
get_entries:
    inc qword ptr [r12+GETDENTS_COUNT]
    jz execution_failure
    mov edi,[r12+DIR_FD]
    lea rsi,[r12+DIR_BUFFER]
    mov edx,DIR_BYTES
    mov eax,217 /* getdents64: libc readdir does not retry EINTR. */
    syscall
    test rax,rax
    jz complete_snapshot
    cmp rax,-2 /* glibc readdir treats a dead directory's ENOENT as EOF. */
    je complete_snapshot
    js directory_iteration_error
    cmp rax,DIR_BYTES
    ja execution_failure
    mov [r12+DIR_LENGTH],rax
    xor r14d,r14d
    mov [r12+DIR_POS],r14
buffered_entry:
    lea r13,[r12+DIR_BUFFER+r14]
    mov rax,[r12+DIR_LENGTH]
    sub rax,r14
    cmp rax,20
    jb execution_failure
    movzx ebx,word ptr [r13+16]
    cmp ebx,20
    jb execution_failure
    cmp rbx,rax
    ja execution_failure
    add r14,rbx
    mov [r12+DIR_POS],r14
    cmp qword ptr [r13],0 /* libc readdir skips removed inode-zero entries. */
    je next_entry
    lea rsi,[r13+19]
    lea rdi,[r13+rbx]
    mov [r12+NAME_POINTER],rsi
    mov rax,rsi
find_name_end:
    cmp rax,rdi
    jae execution_failure
    cmp byte ptr [rax],0
    je name_terminated
    inc rax
    jmp find_name_end
name_terminated:
    sub rax,rsi
    cmp rax,255
    ja execution_failure
    mov [r12+NAME_LENGTH],rax
    cmp rax,1
    jne maybe_dotdot
    cmp byte ptr [rsi],46
    je next_entry
maybe_dotdot:
    cmp rax,2
    jne yielded_task
    cmp word ptr [rsi],0x2e2e
    je next_entry
yielded_task:
    inc qword ptr [r12+TASK_COUNT]
    jz execution_failure
    call check_deadline /* Original for-loop checks after next(), before task?. */
    test eax,eax
    jnz deadline_error
    mov rdi,[r12+NAME_POINTER]
    mov rsi,[r12+NAME_LENGTH]
    xor edx,edx
    xor ecx,ecx
    xor r8d,r8d
    xor r9d,r9d
    call name_entry
    mov rdx,rax
    shr rdx,32
    jnz execution_failure
    cmp eax,2
    ja execution_failure
    test eax,eax
    jnz task_name_error
    lea rdi,[r12+TASK_PATH]
    lea rsi,[rip+task_prefix]
    mov ecx,16
    rep movsb
    mov rsi,[r12+NAME_POINTER]
    mov rcx,[r12+NAME_LENGTH]
    rep movsb
    lea rsi,[rip+children_suffix]
    mov ecx,10
    rep movsb
open_children:
    mov edi,-100
    lea rsi,[r12+TASK_PATH]
    mov edx,0x80000
    xor r10d,r10d
    mov eax,257
    syscall
    cmp rax,-4
    je open_children
    test rax,rax
    js children_open_error
    mov [r12+FILE_FD],eax
    inc qword ptr [r12+FILE_COUNT]
    jz execution_failure
    mov qword ptr [r12+RAW_LENGTH],0
read_children:
    mov edi,[r12+FILE_FD]
    mov r14,[r12+RAW_LENGTH]
    lea rsi,[r12+RAW_BUFFER+r14]
    mov edx,0x100001
    sub rdx,r14
    xor eax,eax
    syscall
    cmp rax,-4
    je read_children
    test rax,rax
    js children_read_error
    jz children_eof
    add r14,rax
    mov [r12+RAW_LENGTH],r14
    add [r12+READ_COUNT],rax
    jc execution_failure
    cmp r14,0x100001
    jb read_children
    ja execution_failure
    call close_children
    mov eax,9 /* Original input limit, before UTF-8/numeric parse. */
    mov edx,8
    mov ecx,100
    jmp semantic_error
children_eof:
    call close_children
    lea rdi,[r12+RAW_BUFFER]
    mov rsi,[r12+RAW_LENGTH]
    lea rdx,[r12+KERNEL_OUTPUT]
    mov ecx,0x100000
    lea r8,[r12+KERNEL_SCRATCH]
    mov r9d,0x100000
    call children_entry
    mov rdx,rax
    shr rdx,32
    jnz execution_failure
    test eax,eax
    jnz children_parse_error
    call merge_set
    jmp next_entry
children_open_error:
    mov edx,6
    jmp children_io_error
children_read_error:
    neg eax
    mov [r12+ERROR_DETAIL],eax
    call close_children
    mov eax,[r12+ERROR_DETAIL]
    neg rax
    mov edx,7
children_io_error:
    cmp rax,-2
    je missing_task
    neg eax
    mov ecx,eax
    mov eax,1
    jmp semantic_error
missing_task:
    mov dword ptr [r12+CHANGED],1
    inc qword ptr [r12+MISSING_COUNT]
    jz execution_failure
    mov dword ptr [r12+ERROR_DETAIL],0
    jmp next_entry
children_parse_error:
    mov ecx,eax
    cmp eax,1
    je children_utf8_error
    cmp eax,4
    jb execution_failure
    cmp eax,6
    ja execution_failure
    add eax,2 /* Native parser 4/5/6 -> original integer class 6/7/8. */
    mov edx,9
    jmp semantic_error
children_utf8_error:
    mov eax,5
    mov edx,9
    jmp semantic_error
task_name_error:
    mov ecx,eax
    add eax,2 /* original task UTF-8 context=3, task shape=4 */
    mov edx,4
    jmp semantic_error
directory_iteration_error:
    neg eax
    mov [r12+ERROR_DETAIL],eax
    call check_deadline /* Even an iterator Err is preceded by ensure(deadline). */
    test eax,eax
    jnz deadline_error
    mov ecx,[r12+ERROR_DETAIL]
    mov eax,1
    mov edx,2
    jmp semantic_error
deadline_error:
    mov eax,2
    mov edx,3
    xor ecx,ecx
semantic_error:
    mov [r12+OUTCOME],eax
    mov [r12+ERROR_STAGE],edx
    mov [r12+ERROR_DETAIL],ecx
    mov qword ptr [r12+SET_COUNT],0
    mov dword ptr [r12+CHANGED],0
complete_snapshot:
    call drop_directory
    jmp scan_done
directory_not_directory:
    mov rax,-20
directory_construct_error:
    neg eax
    mov [r12+ERROR_DETAIL],eax
    mov edi,[r12+DIR_FD]
    mov eax,3
    syscall
    mov [r12+DIRECTORY_CLOSE],rax
    mov dword ptr [r12+DIR_FD],-1
    /* Exact libc profiles differ only in construction-error precedence.
     * Both retain the actual cleanup status and all private call offsets. */
.if PRESERVE_CONSTRUCTION_ERRNO
    .fill 15,1,0x90
.else
    test rax,rax
    jns construction_errno
    neg eax
    mov [r12+ERROR_DETAIL],eax
.endif
construction_errno:
    mov eax,[r12+ERROR_DETAIL]
    neg rax
directory_open_error:
    neg eax
    mov [r12+ERROR_DETAIL],eax
    mov dword ptr [r12+OUTCOME],1
    mov dword ptr [r12+ERROR_STAGE],1
    jmp scan_done
scan_done:
    add rsp,8
    ret
check_deadline:
    mov edi,1 /* CLOCK_MONOTONIC */
    lea rsi,[r12+CLOCKBUF]
    mov eax,228
    syscall
    test rax,rax
    js execution_failure
    mov rax,[r12+CLOCKBUF]
    mov edx,1000000000
    mul rdx
    test rdx,rdx
    jnz execution_failure
    add rax,[r12+CLOCKBUF+8]
    jc execution_failure
    mov [r12+LAST_CLOCK],rax
    cmp rax,[r12+PACKET+1]
    setae al
    movzx eax,al
    ret
close_children:
    mov edi,[r12+FILE_FD]
    mov esi,1 /* Exact retained debug File destruction guard. */
    mov eax,72
    syscall
    cmp rax,-9
    je io_safety_abort
    mov eax,3
    syscall
    mov dword ptr [r12+FILE_FD],-1
    ret
drop_directory:
    mov edi,[r12+DIR_FD]
    mov eax,3
    syscall
    mov [r12+DIRECTORY_CLOSE],rax
    mov dword ptr [r12+DIR_FD],-1
    test rax,rax
    jz directory_dropped
    cmp rax,-4
    jne directory_drop_failure
directory_dropped:
    ret
merge_set:
    mov r13,[r12+SET_COUNT]
    mov r14,[r12+KERNEL_OUTPUT]
    cmp r14,0x3fffe /* A u64 count plus this many u32 values fit the 1 MiB ABI. */
    ja execution_failure
    mov rsi,r13
    add rsi,r14
    jc execution_failure
    mov rax,rsi
    shr rax,62
    jnz execution_failure
    shl rsi,2
    test rsi,rsi
    jz merge_return
    cmp rsi,[r12+MERGE_CAPACITY]
    jbe merge_ready
    mov ebx,4096
grow_capacity:
    cmp rbx,rsi
    jae allocate_merge
    shl rbx,1
    jc execution_failure
    jmp grow_capacity
allocate_merge:
    xor edi,edi
    mov rsi,rbx
    mov edx,3
    mov r10d,34
    mov r8,-1
    xor r9d,r9d
    mov eax,9
    syscall
    cmp rax,-4095
    jae execution_failure
    mov r15,rax
    mov rdi,[r12+MERGE_POINTER]
    mov rsi,[r12+MERGE_CAPACITY]
    test rsi,rsi
    jz store_merge_mapping
    mov eax,11
    syscall
    test rax,rax
    js execution_failure
store_merge_mapping:
    mov [r12+MERGE_POINTER],r15
    mov [r12+MERGE_CAPACITY],rbx
merge_ready:
    mov rsi,[r12+SET_POINTER]
    lea rdi,[r12+KERNEL_OUTPUT+8]
    mov rdx,[r12+MERGE_POINTER]
    xor ebx,ebx
    xor r8d,r8d
    xor r9d,r9d
merge_loop:
    cmp r8,r13
    jae merge_new_tail
    cmp r9,r14
    jae merge_old_tail
    mov eax,[rsi+r8*4]
    mov ecx,[rdi+r9*4]
    cmp eax,ecx
    jb merge_old
    ja merge_new
    inc r9
merge_old:
    inc r8
    jmp merge_write
merge_new:
    inc r9
    mov eax,ecx
merge_write:
    mov [rdx+rbx*4],eax
    inc rbx
    jmp merge_loop
merge_new_tail:
    cmp r9,r14
    jae merge_done
    mov eax,[rdi+r9*4]
    inc r9
    mov [rdx+rbx*4],eax
    inc rbx
    jmp merge_new_tail
merge_old_tail:
    cmp r8,r13
    jae merge_done
    mov eax,[rsi+r8*4]
    inc r8
    mov [rdx+rbx*4],eax
    inc rbx
    jmp merge_old_tail
merge_done:
    mov [r12+SET_COUNT],rbx
    mov rax,[r12+SET_POINTER]
    mov rdx,[r12+MERGE_POINTER]
    mov [r12+SET_POINTER],rdx
    mov [r12+MERGE_POINTER],rax
    mov rax,[r12+SET_CAPACITY]
    mov rdx,[r12+MERGE_CAPACITY]
    mov [r12+SET_CAPACITY],rdx
    mov [r12+MERGE_CAPACITY],rax
merge_return:
    ret
build_record:
    lea rdi,[r12+RESULT]
    xor eax,eax
    mov ecx,RESULT_BYTES/8
    rep stosq
    movabs rax,0x3130303044484357 /* WCHD0001 */
    mov [r12+RESULT],rax
    movzx eax,byte ptr [r12+PACKET]
    mov [r12+RESULT+8],eax
    mov eax,[r12+OUTCOME]
    mov [r12+RESULT+12],eax
    mov eax,[r12+ERROR_STAGE]
    mov [r12+RESULT+16],eax
    mov eax,[r12+ERROR_DETAIL]
    mov [r12+RESULT+20],eax
    mov eax,[r12+CHANGED]
    mov [r12+RESULT+24],eax
    mov rax,[r12+SET_COUNT]
    mov [r12+RESULT+32],rax
    mov rax,[r12+REQUESTS]
    mov [r12+RESULT+40],rax
    mov rax,[r12+PACKET+1]
    mov [r12+RESULT+48],rax
    mov rax,[r12+LAST_CLOCK]
    mov [r12+RESULT+56],rax
    mov rax,[r12+TASK_COUNT]
    mov [r12+RESULT+64],rax
    mov rax,[r12+MISSING_COUNT]
    mov [r12+RESULT+72],rax
    mov rax,[r12+READ_COUNT]
    mov [r12+RESULT+80],rax
    mov rax,[r12+GETDENTS_COUNT]
    mov [r12+RESULT+88],rax
    mov rax,[r12+DIRECTORY_CLOSE]
    mov [r12+RESULT+96],rax
    mov rax,[r12+FILE_COUNT]
    mov [r12+RESULT+104],rax
    ret
publish:
    call build_record
    lea rsi,[r12+RESULT]
    mov edx,RESULT_BYTES
    call write_all
    mov rsi,[r12+SET_POINTER]
    mov rdx,[r12+SET_COUNT]
    shl rdx,2
    call write_all
    jmp request
/* Private qualification FFI, not an ELF process entry or stdin command.
 * Input: rdi = absolute CLOCK_MONOTONIC nanoseconds, no supplied identity.
 * Result: owned opaque state handle. It contains the completed actual record
 * and sorted set and must be released once by borrowed_release below.
 */
borrowed_scan:
    push rbx
    push rbp
    push r12
    push r13
    push r14
    push r15
    sub rsp,8
    mov r13,rdi
    call new_state
    mov r12,rax
    mov dword ptr [r12+BORROWED],1
    mov byte ptr [r12+PACKET],1
    mov [r12+PACKET+1],r13
    mov qword ptr [r12+REQUESTS],1
    call scan
    call build_record
    mov rax,r12
    add rsp,8
    pop r15
    pop r14
    pop r13
    pop r12
    pop rbp
    pop rbx
    ret
/* Unsafe private FFI: the caller supplies exactly its live returned handle,
 * releases it once, and must not use the result after this return. Normal
 * owner state is never released through this qualification interface. */
borrowed_release:
    push r12
    mov r12,rdi
    movabs rax,0x31303030504e5357
    cmp [r12+STATE_COOKIE],rax
    jne execution_failure
    cmp dword ptr [r12+BORROWED],1
    jne execution_failure
    mov qword ptr [r12+STATE_COOKIE],0
    mov rsi,[r12+SET_CAPACITY]
    test rsi,rsi
    jz release_merge
    mov rdi,[r12+SET_POINTER]
    mov eax,11
    syscall
    test rax,rax
    js execution_failure
release_merge:
    mov rsi,[r12+MERGE_CAPACITY]
    test rsi,rsi
    jz release_base
    mov rdi,[r12+MERGE_POINTER]
    mov eax,11
    syscall
    test rax,rax
    js execution_failure
release_base:
    mov rdi,r12
    mov esi,BASE_BYTES
    mov eax,11
    syscall
    test rax,rax
    js execution_failure
    xor eax,eax
    pop r12
    ret
write_all:
    test rdx,rdx
    jz write_done
write_more:
    mov edi,1
    mov eax,1
    syscall
    cmp rax,-4
    je write_more
    test rax,rax
    jle execution_failure
    cmp rax,rdx
    ja execution_failure
    add rsi,rax
    sub rdx,rax
    jnz write_more
write_done:
    ret
eof:
    test r14,r14
    jnz protocol_failure
    xor edi,edi
    jmp exit_process
protocol_failure:
    mov edi,64
    jmp exit_process
directory_drop_failure:
    mov edi,101
    jmp exit_process
execution_failure:
    mov edi,71
exit_process:
    mov eax,231
    syscall
    ud2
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
task_directory:
    .asciz "/proc/self/task"
task_prefix:
    .ascii "/proc/self/task/"
children_suffix:
    .asciz "/children"
