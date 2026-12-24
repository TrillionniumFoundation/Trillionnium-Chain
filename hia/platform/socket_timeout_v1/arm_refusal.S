/* Test-only direct transport misuse. Each malformed request must trap before syscall. */
.text
.global _start
_start:
    mov x0,#-1
    mov x1,#54
    mov x2,#1
    mov x3,#20
    mov x4,#0
    mov x5,#1
    mov x6,#16
#if BAD == 1
    mov x1,#208
#elif BAD == 2
    mov x2,#2
#elif BAD == 3
    mov x3,#22
#elif BAD == 4
    mov x4,#-1
#elif BAD == 5
    mov x5,#0x4240
    movk x5,#0x000f,lsl #16
#elif BAD == 6
    mov x6,#15
#else
#error exact BAD variant required
#endif
    bl st_setsockopt_raw
    mov x0,#99
    mov x8,#93
    svc #0
.section .note.GNU-stack,"",%progbits
