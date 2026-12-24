/* Independent build-only listing of the HIA emitter's fixed syscall adapter.
 * Normal ELF entry admits one u32 PID, never a supplied path or descriptor.
 * The separately emitted held-reader fixture starts at held_entry and reads fd0.
 * Both entries share the exact original-bounded read, close and parser body.
 */
.intel_syntax noprefix
.text
.globl _start
.set MEMORY, 1114112
.set RESPONSE, 256
.set RAW, 4096
.set MAX_INPUT, 1048576
.set parser, .Lstart + 3920
_start:
.Lstart:
    xor ebp,ebp
    jmp initialize
held_entry:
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
    movabs rax,0x313030304f495057 /* WPIO0001 */
    mov [r12+RESPONSE],rax
    mov qword ptr [r12+RESPONSE+56],-4096
    test ebp,ebp
    jnz held_descriptor
    xor r14d,r14d
input_read:
    xor edi,edi
    lea rsi,[r12+r14]
    mov edx,4
    sub rdx,r14
    xor eax,eax
    syscall
    cmp rax,-4
    je input_read
    test rax,rax
    js internal_failure
    jz protocol_failure
    add r14,rax
    cmp r14,4
    jb input_read
    ja internal_failure
input_eof:
    xor edi,edi
    lea rsi,[r12+4]
    mov edx,1
    xor eax,eax
    syscall
    cmp rax,-4
    je input_eof
    test rax,rax
    js internal_failure
    jnz protocol_failure
    mov eax,[r12]
    mov [r12+RESPONSE+16],eax
    lea rdi,[r12+120]
    mov byte ptr [rdi],0
    sub rdi,5
    mov dword ptr [rdi],0x6174732f /* /sta */
    mov byte ptr [rdi+4],0x74
    mov ecx,10
decimal_pid:
    xor edx,edx
    div ecx
    add dl,48
    dec rdi
    mov [rdi],dl
    test eax,eax
    jnz decimal_pid
    sub rdi,6
    mov dword ptr [rdi],0x6f72702f /* /pro */
    mov word ptr [rdi+4],0x2f63 /* c/ */
    mov r15,rdi
open_proc:
    mov edi,-100
    mov rsi,r15
    mov edx,0x80000 /* O_RDONLY | O_CLOEXEC */
    xor r10d,r10d
    mov eax,257
    syscall
    cmp rax,-4
    je open_proc
    test rax,rax
    js open_error
    mov r13,rax
    jmp begin_read
held_descriptor:
    xor r13d,r13d
begin_read:
    xor r14d,r14d
bounded_read:
    mov edi,r13d
    lea rsi,[r12+RAW+r14]
    mov edx,MAX_INPUT+1
    sub rdx,r14
    xor eax,eax
    syscall
    cmp rax,-4
    je bounded_read
    test rax,rax
    js read_error
    jz read_complete
    add r14,rax
    cmp r14,MAX_INPUT+1
    jb bounded_read
    ja internal_failure
    call close_owned
    mov dword ptr [r12+RESPONSE+8],4
    mov dword ptr [r12+RESPONSE+12],100
    mov dword ptr [r12+RESPONSE+20],4
    jmp publish
read_complete:
    call close_owned
parse_actual_bytes:
    lea rdi,[r12+RAW]
    mov rsi,r14
    lea rdx,[r12+RESPONSE+32]
    mov ecx,20
    xor r8d,r8d
    xor r9d,r9d
    call parser
    mov rdx,rax
    shr rdx,32
    jnz internal_failure
    cmp eax,7
    ja internal_failure
    mov [r12+RESPONSE+12],eax
    mov dword ptr [r12+RESPONSE+20],3
    test eax,eax
    jz publish
    mov dword ptr [r12+RESPONSE+8],3
    jmp publish
open_error:
    neg eax
    mov [r12+RESPONSE+12],eax
    mov dword ptr [r12+RESPONSE+20],1
    xor r14d,r14d
    jmp classify_io_error
read_error:
    neg eax
    mov [r12+RESPONSE+12],eax
    mov dword ptr [r12+RESPONSE+20],2
    call close_owned
    mov eax,[r12+RESPONSE+12]
classify_io_error:
    mov edx,2
    cmp eax,2 /* Only ErrorKind::NotFound becomes None in original identity. */
    jne io_error_ready
    mov edx,1
io_error_ready:
    mov [r12+RESPONSE+8],edx
publish:
    mov [r12+RESPONSE+24],r14
    xor r14d,r14d
write_result:
    mov edi,1
    lea rsi,[r12+RESPONSE+r14]
    mov edx,64
    sub rdx,r14
    mov eax,1
    syscall
    cmp rax,-4
    je write_result
    test rax,rax
    jle internal_failure
    add r14,rax
    cmp r14,64
    jb write_result
    ja internal_failure
    xor edi,edi
    jmp exit_process
close_owned:
    mov edi,r13d
    mov eax,3
    syscall
    mov [r12+RESPONSE+56],rax
    ret
protocol_failure:
    mov edi,64
    jmp exit_process
internal_failure:
    mov edi,71
exit_process:
    mov eax,60
    syscall
    ud2
