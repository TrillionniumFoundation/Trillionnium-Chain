/* Fixed private sealed reader, fd0 held original, fd1 receipts, fd2 commands. */
.intel_syntax noprefix
.text
.globl _start
.set cursor, .Lstart + 4096
.set CONTROL, 216
.set FRAME, 256
.set OUT, 304
.set RESPONSE, 368
.set BUFFER, RESPONSE + 9
.set LIMIT, 65536
_start:
.Lstart:
    cmp qword ptr [rsp],1
    jne protocol
    xor edi,edi
    mov esi,73728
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
    test eax,eax
    je protocol
    cmp dword ptr [r12],0x31525343 /* CSR1 */
    jne protocol
    cmp dword ptr [r12+4],0
    jne protocol
    mov r13,[r12+24]
    test r13,r13
    jz protocol
    cmp r13,196608
    ja protocol
    call admission
    xor r14d,r14d
    mov byte ptr [r12+RESPONSE],0
    lea rsi,[r12+RESPONSE]
    mov edx,1
    call write_frame
command:
    lea rsi,[r12+CONTROL]
    mov edx,9
    call read_frame
    test eax,eax
    je abandon
    movzx eax,byte ptr [r12+CONTROL]
    mov r15,[r12+CONTROL+1]
    cmp eax,3
    je read_request
    cmp eax,4
    je finish
    ja protocol
    call run_cursor
    test eax,eax
    jz moved
    cmp eax,1
    jne engine
    mov byte ptr [r12+RESPONSE],1
    mov qword ptr [r12+RESPONSE+1],0
    jmp ordinary
moved:
    mov r14,[r12+OUT]
    mov byte ptr [r12+RESPONSE],0
    mov [r12+RESPONSE+1],r14
ordinary:
    lea rsi,[r12+RESPONSE]
    mov edx,9
    call write_frame
    jmp command
read_request:
    cmp r15,LIMIT
    ja protocol
    mov eax,3
    call run_cursor
    test eax,eax
    jne engine
    mov rbx,[r12+OUT]
    test rbx,rbx
    jz empty_read
    cmp rbx,r15
    ja engine
    mov edx,ebx
    mov r10,r14
    lea rsi,[r12+BUFFER]
    xor edi,edi
    mov eax,17
    syscall                        /* one original Read, including short count */
    test rax,rax
    js read_error
    cmp rax,rbx
    ja engine
    mov rbx,rax
    jmp read_commit
empty_read:
    xor ebx,ebx
read_commit:
    mov eax,4
    call run_cursor_full
    test eax,eax
    jne engine
    mov r14,[r12+OUT]
    mov byte ptr [r12+RESPONSE],0
    mov [r12+RESPONSE+1],rbx
    lea rsi,[r12+RESPONSE]
    lea rdx,[rbx+9]
    call write_frame
    jmp command
read_error:
    neg eax
    mov byte ptr [r12+RESPONSE],2
    mov [r12+RESPONSE+1],rax
    jmp ordinary
finish:
    test r15,r15
    jne protocol
    lea rsi,[r12+CONTROL]
    mov edx,1
    call read_frame
    test eax,eax
    jne protocol
    call admission
    call close_member
    mov byte ptr [r12+RESPONSE],3
    lea rsi,[r12+RESPONSE]
    mov edx,1
    call write_frame
    xor edi,edi
    jmp exit
abandon:
    call admission
    call close_member
    xor edi,edi
    jmp exit
close_member:
    xor edi,edi
    mov eax,3
    syscall
    test rax,rax
    jne bad_member
    ret
run_cursor:
    xor ebx,ebx
run_cursor_full:
    mov [r12+FRAME],al
    mov [r12+FRAME+1],r14
    mov [r12+FRAME+9],r13
    mov [r12+FRAME+17],r15
    mov [r12+FRAME+25],rbx
    lea rdi,[r12+FRAME]
    mov esi,33
    lea rdx,[r12+OUT]
    mov ecx,8
    lea r8,[r12+RESERVE]
    mov r9d,1
    sub rsp,8
    call cursor
    add rsp,8
    mov rdx,rax
    shr rdx,32
    test rdx,rdx
    jne engine
    ret
.set RESERVE, 320
pipe_type:
    lea rsi,[r12+64]
    mov eax,5
    syscall
    test rax,rax
    jne protocol
    mov eax,[r12+88]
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
    jne bad_member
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
    js bad_member
    and eax,0x2f
    cmp eax,0x2f
    jne bad_member
    xor edi,edi
    xor esi,esi
    mov edx,1
    mov eax,8
    syscall
    cmp rax,[r12+32]
    jne bad_member
    ret
read_frame:
    mov r9,rdx
read_more:
    mov edi,2
    xor eax,eax
    syscall
    cmp rax,-4
    je read_more
    test rax,rax
    js protocol
    jz clean_eof
    cmp rax,rdx
    ja protocol
    add rsi,rax
    sub rdx,rax
    jne read_more
    mov eax,1
    ret
clean_eof:
    cmp rdx,r9
    jne protocol
    ret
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
