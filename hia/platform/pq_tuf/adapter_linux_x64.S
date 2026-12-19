/* Build-only reference for the source-emitted ordinary native TUF message owner.
 * Parsed Value transport is not trusted configuration or signature authority.
 * One static ELF, one private raw/work mapping pair per request, no host callback.
 */
.intel_syntax noprefix
.text
.globl _start
.set kernel, .Lstart + 3920
_start:
.Lstart:
    cmp qword ptr [rsp],1
    jne protocol_failure
    sub rsp,128
    mov r12,rsp
    mov qword ptr [r12+8],0
packet:
    xor ebx,ebx
read_header:
    xor edi,edi
    lea rsi,[r12+rbx]
    mov edx,8
    sub rdx,rbx
    xor eax,eax
    syscall
    cmp rax,-4
    je read_header
    test rax,rax
    js io_failure
    jz header_eof
    add rbx,rax
    cmp rbx,8
    jb read_header
    mov r14,[r12]
    cmp r14,17
    jb protocol_failure
    movabs rax,0x7ffffffffffff000
    cmp r14,rax
    ja protocol_failure
    mov rsi,r14
    call allocate
    mov r13,rax
    xor ebx,ebx
read_input:
    xor edi,edi
    lea rsi,[r13+rbx]
    mov rdx,r14
    sub rdx,rbx
    xor eax,eax
    syscall
    cmp rax,-4
    je read_input
    test rax,rax
    js io_failure
    jz protocol_failure
    add rbx,rax
    cmp rbx,r14
    jb read_input
    /* Compute storage from the admitted frame extent, never supplied counts. */
    mov rax,r14
    sub rax,17
    mov rcx,[r13]
    cmp rcx,rax
    ja invalid_scheme_extent
    mov rax,r14
    sub rax,rcx
    sub rax,12
    xor edx,edx
    mov ecx,5
    div rcx
    add rax,2
    jc memory_failure
    mov ecx,104
    mul rcx
    test rdx,rdx
    jnz memory_failure
    add rax,135424
    jc memory_failure
    mov rbp,rax
    jmp allocate_work
invalid_scheme_extent:
    mov ebp,135736
allocate_work:
    mov rsi,rbp
    call allocate
    mov r15,rax
    mov rdi,r13
    mov rsi,r14
    lea rdx,[r12+16]
    mov ecx,68
    mov r8,r15
    mov r9,rbp
    call kernel
    mov [r12+104],eax
    mov dword ptr [r12+108],0
    test eax,eax
    jnz release
    mov dword ptr [r12+108],68
release:
    mov rdi,r15
    mov rsi,rbp
    mov eax,11
    syscall
    test rax,rax
    jnz memory_failure
    mov rdi,r13
    mov rsi,r14
    mov eax,11
    syscall
    test rax,rax
    jnz memory_failure
    add qword ptr [r12+8],1
    jc invariant_failure
    movabs rax,0x313047534d465554 /* TUFMSG01 */
    mov [r12+88],rax
    mov rax,[r12+8]
    mov [r12+96],rax
    lea rsi,[r12+88]
    mov edx,24
    call write_all
    cmp dword ptr [r12+108],0
    je packet
    lea rsi,[r12+16]
    mov edx,68
    call write_all
    jmp packet
header_eof:
    test rbx,rbx
    jnz protocol_failure
    xor edi,edi
    jmp exit
allocate:
    xor edi,edi
    mov edx,3
    mov r10d,34
    mov r8,-1
    xor r9d,r9d
    mov eax,9
    syscall
    cmp rax,-4095
    jae memory_failure
    ret
write_all:
    mov edi,1
    mov eax,1
    syscall
    cmp rax,-4
    je write_all
    test rax,rax
    jle io_failure
    add rsi,rax
    sub rdx,rax
    jnz write_all
    ret
protocol_failure:
    mov edi,64
    jmp exit
memory_failure:
    mov edi,72
    jmp exit
invariant_failure:
    mov edi,73
    jmp exit
io_failure:
    mov edi,74
exit:
    mov eax,60
    syscall
    ud2
