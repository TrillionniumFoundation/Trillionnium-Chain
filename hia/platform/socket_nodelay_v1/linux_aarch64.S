/* Standalone borrowed TCP_NODELAY syscall transport, Linux AArch64 LP64.
 * Action identifier 54 maps to the actual native setsockopt ordinal 208. */
.text
.globl nd_setsockopt_raw
.type nd_setsockopt_raw,%function
nd_setsockopt_raw:
    cmp x1,#54
    b.ne .Lrefuse
    cmp x2,#6
    b.ne .Lrefuse
    cmp x3,#1
    b.ne .Lrefuse
    cmp w4,#1
    b.hi .Lrefuse
    cmp x5,#4
    b.ne .Lrefuse
    sub sp,sp,#16
    str w4,[sp]
    mov x1,x2
    mov x2,x3
    mov x3,sp
    mov x4,x5
    mov x8,#208
    svc #0
    add sp,sp,#16
    ret
.Lrefuse:
    brk #0
.size nd_setsockopt_raw,.-nd_setsockopt_raw
.section .note.GNU-stack,"",@progbits
