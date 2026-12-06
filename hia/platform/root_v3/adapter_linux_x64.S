/* Reviewed mechanical carrier. The runtime artifact is emitted by HIA.
 * HIA owns roster bytes, signature arithmetic, budgets, and every decision.
 * The adapter supplies private mappings, blocking pipes, and actual monotonic
 * time. No clock value or mathematical result is accepted from the command. */
.intel_syntax noprefix
.text
.globl _start
.set owner_image, .Lstart + 4096
_start:
.Lstart:
    cld
    cmp qword ptr [rsp],1
    jne protocol
    sub rsp,640
    mov rbp,rsp
    xor ebx,ebx
check_descriptors:
    imul eax,ebx,144
    lea rsi,[rbp+rax+64]
    mov edi,ebx
    mov eax,5
    syscall
    test rax,rax
    jne protocol
    imul eax,ebx,144
    mov edx,[rbp+rax+88]
    and edx,61440
    cmp edx,4096
    jne protocol
    mov edi,ebx
    mov esi,3
    mov eax,72
    syscall
    test rax,rax
    js protocol
    test eax,2048
    jne protocol
    and eax,3
    test ebx,ebx
    jnz output_descriptor
    test eax,eax
    jne protocol
    jmp descriptor_next
output_descriptor:
    cmp eax,1
    jne protocol
descriptor_next:
    inc ebx
    cmp ebx,3
    jb check_descriptors
    mov rax,[rbp+64]
    cmp rax,[rbp+208]
    jne pair02
    mov rax,[rbp+72]
    cmp rax,[rbp+216]
    je protocol
pair02:
    mov rax,[rbp+64]
    cmp rax,[rbp+352]
    jne pair12
    mov rax,[rbp+72]
    cmp rax,[rbp+360]
    je protocol
pair12:
    mov rax,[rbp+208]
    cmp rax,[rbp+352]
    jne allocate
    mov rax,[rbp+216]
    cmp rax,[rbp+360]
    je protocol
allocate:
    mov esi,1048576
    call mapping
    mov r12,rax
    mov esi,262144
    call mapping
    mov r13,rax
    mov esi,262144
    call mapping
    mov r14,rax
    mov qword ptr [rbp+8],262144
capture:
    mov rdi,r12
    mov esi,1048576
    mov edx,3
    mov eax,10
    syscall
    test rax,rax
    jne resource
    mov rsi,rbp
    mov edx,8
    call read_exact
    mov r15,[rbp]
    cmp r15,64
    jb protocol
    cmp r15,1048576
    ja protocol
    mov rsi,r12
    mov rdx,r15
    call read_exact
    mov rdi,r12
    mov esi,1048576
    mov edx,1
    mov eax,10
    syscall
    test rax,rax
    jne resource
invoke:
    mov rdi,r12
    mov rsi,r15
    mov rdx,r13
    mov ecx,262144
    mov r8,r14
    mov r9,[rbp+8]
    call owner_image
    cmp eax,1
    je response
    cmp eax,2
    je grow
    cmp eax,4
    je closed
    cmp eax,7
    je clock
    cmp eax,8
    je arithmetic
    jmp invariant
grow:
    mov rdx,[r14+80]
    cmp rdx,[rbp+8]
    jbe invariant
    mov rbx,[rbp+8]
grow_size:
    shl rbx,1
    jc resource
    test rbx,rbx
    js resource
    cmp rbx,rdx
    jb grow_size
    mov rdi,r14
    mov rsi,[rbp+8]
    mov rdx,rbx
    mov r10d,1
    mov eax,25
    syscall
    cmp rax,-4095
    jae resource
    mov r14,rax
    mov [rbp+8],rbx
    jmp invoke
clock:
    mov edi,1
    lea rsi,[rbp+512]
    mov eax,228
    syscall
    test rax,rax
    jne clock_error
    mov rax,[rbp+512]
    test rax,rax
    js invariant
    mov rbx,[rbp+520]
    cmp rbx,1000000000
    jae invariant
    mov edx,1000000000
    mul rdx
    test rdx,rdx
    jnz resource
    add rax,rbx
    jc resource
    mov [r14+136],rax
    mov qword ptr [r14+144],0
    add qword ptr [r14+152],1
    jc invariant
    jmp invoke
clock_error:
    mov [r14+144],rax
    jmp invoke
arithmetic:
    cmp qword ptr [r14+128],6
    jne invariant
    mov rax,[r14+1120]
    test rax,rax
    jz invariant
    cmp rax,65536
    ja invariant
    lea rbx,[rip+owner_image]
    add rbx,[rip+image_sizes]
    cmp qword ptr [r14+1128],1
    je arithmetic_ready
    cmp qword ptr [r14+1128],2
    jne invariant
    add rbx,[rip+image_sizes+8]
arithmetic_ready:
    lea rdi,[r14+4096]
    mov esi,65536
    mov edx,1
    mov eax,10
    syscall
    test rax,rax
    jne resource
    lea rdi,[r14+4096]
    mov rsi,[r14+1120]
    lea rdx,[r14+1024]
    mov ecx,32
    mov r8,r13
    mov r9d,262144
    call rbx
    mov [r14+1136],rax
    lea rdi,[r14+4096]
    mov esi,65536
    mov edx,3
    mov eax,10
    syscall
    test rax,rax
    jne resource
    jmp invoke
closed:
    mov rdi,r14
    mov rcx,[rbp+8]
    shr rcx,3
    xor eax,eax
    repe scasq
    jne invariant
    mov eax,4
response:
    mov [rbp+24],rax
    mov rax,[r13+40]
    add rax,64
    jc invariant
    cmp rax,65664 /* snapshot65536 + checkpoint64 + header64 */
    ja invariant
    mov [rbp+32],rax
    mov rax,0x3130303052505653 /* SVPR0001 */
    cmp [r13],rax
    jne invariant
    lea rsi,[rbp+32]
    mov edx,8
    call write_exact
    mov rsi,r13
    mov rdx,[rbp+32]
    call write_exact
    cmp qword ptr [rbp+24],4
    jne capture
    mov rdi,r14
    mov rsi,[rbp+8]
    mov eax,11
    syscall
    test rax,rax
    jne resource
    mov rdi,r13
    mov esi,262144
    mov eax,11
    syscall
    test rax,rax
    jne resource
    mov rdi,r12
    mov esi,1048576
    mov eax,11
    syscall
    test rax,rax
    jne resource
    xor edi,edi
    jmp exit
mapping:
    xor edi,edi
    mov edx,3
    mov r10d,34
    mov r8d,-1
    xor r9d,r9d
    mov eax,9
    syscall
    cmp rax,-4095
    jae resource
    ret
read_exact:
    xor edi,edi
    xor eax,eax
    syscall
    cmp rax,-4
    je read_exact
    test rax,rax
    jle io
    add rsi,rax
    sub rdx,rax
    jnz read_exact
    ret
write_exact:
    mov edi,1
    mov eax,1
    syscall
    cmp rax,-4
    je write_exact
    test rax,rax
    jle io
    add rsi,rax
    sub rdx,rax
    jnz write_exact
    ret
protocol:
    mov edi,64
    jmp exit
resource:
    mov edi,72
    jmp exit
invariant:
    mov edi,73
    jmp exit
io:
    mov edi,74
exit:
    mov eax,60
    syscall
    ud2
.balign 8
image_sizes:
    .quad 0,0
