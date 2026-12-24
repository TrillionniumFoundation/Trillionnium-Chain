/* Experimental AArch64 LP64 transport. Source HIA action 16 means ioctl,
 * not the native AArch64 syscall ordinal. Only the validated FIONBIO
 * request is mapped to ioctl(29), with an LP64-aligned stack c_int. */
.text
.globl nb_ioctl_raw
.type nb_ioctl_raw,%function
nb_ioctl_raw:
    cmp x1, #16
    b.ne .Lrefuse
    mov x4, #0x5421
    cmp x2, x4
    b.ne .Lrefuse
    cmp w3, #1
    b.hi .Lrefuse
    sub sp, sp, #16
    str w3, [sp]
    mov x1, x2
    mov x2, sp
    mov x8, #29
    svc #0
    add sp, sp, #16
    ret
.Lrefuse:
    brk #0
.size nb_ioctl_raw,.-nb_ioctl_raw
.section .note.GNU-stack,"",%progbits
