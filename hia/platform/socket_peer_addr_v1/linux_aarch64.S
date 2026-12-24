/* Borrowed getpeername transport: semantic x86-64 action 52, Linux AArch64 205. */
.text
.global pa_getpeername_raw
.type pa_getpeername_raw,%function
pa_getpeername_raw:
    cmp x1,#52
    b.ne .Lrefuse
    mov x1,x2
    mov x2,x3
    mov x8,#205
    svc #0
    ret
.Lrefuse:
    brk #0
.size pa_getpeername_raw,.-pa_getpeername_raw
.section .note.GNU-stack,"",%progbits
