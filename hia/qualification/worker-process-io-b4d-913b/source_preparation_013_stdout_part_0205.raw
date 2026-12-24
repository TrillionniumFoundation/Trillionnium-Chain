/* Borrowed fixed timeout: semantic x86-64 action 54, Linux AArch64 setsockopt 208. */
.text
.global st_setsockopt_raw
.type st_setsockopt_raw,%function
st_setsockopt_raw:
    cmp x1,#54
    b.ne .Lrefuse
    cmp x2,#1
    b.ne .Lrefuse
    cmp x3,#20
    b.eq .Loption
    cmp x3,#21
    b.ne .Lrefuse
.Loption:
    cmp x4,#0
    b.lt .Lrefuse
    movz x9,#0x423f
    movk x9,#0x000f,lsl #16
    cmp x5,x9
    b.hi .Lrefuse
    cmp x6,#16
    b.ne .Lrefuse
    stp x4,x5,[sp,#-16]!
    mov x1,x2
    mov x2,x3
    mov x3,sp
    mov x4,#16
    mov x8,#208
    svc #0
    add sp,sp,#16
    ret
.Lrefuse:
    brk #0
.size st_setsockopt_raw,.-st_setsockopt_raw
.section .note.GNU-stack,"",%progbits
