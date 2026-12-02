/* Private Linux x86-64 held verifier: fd0 exact sealed OFD, fd2 anonymous
 * command pipe, fd1 receipt pipe. Original payload never leaves the arena. */
.intel_syntax noprefix
.text
.globl _start
.set stock256, .Lstart + 4096
.set stock512, stock256 + 74732
.set FRAME, 256
.set PAYLOAD, FRAME + 9
.set OUT, 66048
.set WORK256, 69632
.set WORK512, 73728
.set IO, 216
.macro STOCK target, input, count, output, width, work, bound
    lea rdi,[r12 + \input]
    mov rsi,\count
    lea rdx,[r12 + \output]
    mov ecx,\width
    lea r8,[r12 + \work]
    mov r9d,\bound
    call \target
    test rax,rax
    jne engine
.endm
_start:
.Lstart:
    cmp qword ptr [rsp],1
    jne protocol
    xor edi,edi
    mov esi,208896
    mov edx,3
    mov r10d,34
    mov r8d,-1
    xor r9d,r9d
    mov eax,9
    syscall
    cmp rax,-4095
    jae engine
    mov r12,rax
    mov edi,1
    call pipe_type
    mov edi,2
    call pipe_type
    mov rsi,r12
    mov edx,40
    call read_frame
    cmp dword ptr [r12],0x31465343 /* CSF1 */
    jne protocol
    cmp dword ptr [r12+4],0
    jne protocol
    mov r13,[r12+24]
    test r13,r13
    jz protocol
    cmp r13,196608
    ja protocol
    call admission
    mov byte ptr [r12+FRAME],0
    mov [r12+FRAME+1],r13
    STOCK stock256,FRAME,9,OUT,32,WORK256,1224
    STOCK stock512,FRAME,9,OUT+32,64,WORK512,131256
    xor r14d,r14d
    call acknowledge
command:
    lea rsi,[r12+IO]
    mov edx,1
    call read_frame
    cmp byte ptr [r12+IO],2
    je finish
    cmp byte ptr [r12+IO],1
    jne protocol
    cmp r14,r13
    jae protocol
    mov r15,r13
    sub r15,r14
    cmp r15,65536
    jbe exact_count
    mov r15d,65536
exact_count:
    xor ebx,ebx
pread_loop:
    cmp rbx,r15
    je updates
    mov r10,r14
    add r10,rbx
    lea rsi,[r12+rbx+PAYLOAD]
    mov rdx,r15
    sub rdx,rbx
    xor edi,edi
    mov eax,17
    syscall
    cmp rax,-4
    je pread_loop
    test rax,rax
    js raw_error
    jz short_read
    cmp rax,rdx
    ja engine
    add rbx,rax
    jmp pread_loop
updates:
    mov byte ptr [r12+FRAME],1
    mov [r12+FRAME+1],r14
    lea rbx,[r15+9]
    STOCK stock512,FRAME,rbx,OUT+32,64,WORK512,131256
    mov byte ptr [r12+FRAME+8],1
    lea rbx,[r15+1]
    STOCK stock256,FRAME+8,rbx,OUT,32,WORK256,1224
    add r14,r15
    call acknowledge
    jmp command
finish:
    cmp r14,r13
    jne protocol
finish_eof:
    mov edi,2
    lea rsi,[r12+IO]
    mov edx,1
    xor eax,eax
    syscall
    cmp rax,-4
    je finish_eof
    test rax,rax
    jne protocol
    call admission
    xor edi,edi
    mov eax,3
    syscall
    test rax,rax
    js raw_error
    mov byte ptr [r12+FRAME],2
    STOCK stock256,FRAME,1,OUT,32,WORK256,1224
    STOCK stock512,FRAME,1,OUT+32,64,WORK512,131256
    lea rsi,[r12+OUT]
    mov edx,96
    call write_frame
    xor edi,edi
    jmp exit
pipe_type:
    lea rsi,[r12+64]
    mov eax,5
    syscall
    test rax,rax
    jne protocol
    mov eax,[r12+64+24]
    and eax,0xf000
    cmp eax,0x1000
    jne protocol
    ret
admission:
    xor edi,edi
    lea rsi,[r12+64]
    mov eax,5
    syscall
    test rax,rax
    js raw_error
    mov rax,[r12+64]
    cmp rax,[r12+8]
    jne bad_member
    mov rax,[r12+72]
    cmp rax,[r12+16]
    jne bad_member
    cmp qword ptr [r12+80],0
    jne bad_member
    cmp dword ptr [r12+88],0x8100
    jne bad_member
    cmp r13,[r12+112]
    jne bad_member
    xor edi,edi
    mov esi,1034
    mov eax,72
    syscall
    test rax,rax
    js raw_error
    and eax,0x2f
    cmp eax,0x2f
    jne bad_member
    xor edi,edi
    xor esi,esi
    mov edx,1
    mov eax,8
    syscall
    test rax,rax
    js raw_error
    cmp rax,[r12+32]
    jne bad_member
    ret
read_frame:
    mov edi,2
    xor eax,eax
    syscall
    cmp rax,-4
    je read_frame
    test rax,rax
    jle protocol
    cmp rax,rdx
    ja protocol
    add rsi,rax
    sub rdx,rax
    jne read_frame
    ret
acknowledge:
    mov byte ptr [r12+IO],0
    lea rsi,[r12+IO]
    mov edx,1
write_frame:
    mov edi,1
    mov eax,1
    syscall
    cmp rax,-4
    je write_frame
    test rax,rax
    jle protocol
    cmp rax,rdx
    ja protocol
    add rsi,rax
    sub rdx,rax
    jne write_frame
    ret
raw_error:
    neg eax
    mov [r12+IO],eax
    lea rsi,[r12+IO]
    mov edx,4
    call write_frame
    mov edi,74
    jmp exit
short_read:
    mov edi,71
    jmp exit
bad_member:
    mov edi,70
    jmp exit
protocol:
    mov edi,72
    jmp exit
engine:
    mov edi,73
exit:
    mov eax,60
    syscall
    ud2
