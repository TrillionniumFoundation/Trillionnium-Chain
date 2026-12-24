/* Experimental Linux AArch64 LP64 syscall transport. No retry/error policy
 * and no socket ownership mutation; C ABI mirrors the unchanged x64 shim. */
.text
.globl tf_timeout_raw
.type tf_timeout_raw,%function
tf_timeout_raw:
    sub sp, sp, #16
    stp x2, x3, [sp]
    mov w2, w1
    mov w1, #1
    mov x3, sp
    mov x4, #16
    mov x8, #208
    svc #0
    add sp, sp, #16
    ret
.size tf_timeout_raw,.-tf_timeout_raw
.globl tf_recv_raw
.type tf_recv_raw,%function
tf_recv_raw:
    mov x3, #0
    mov x4, #0
    mov x5, #0
    mov x8, #207
    svc #0
    ret
.size tf_recv_raw,.-tf_recv_raw
.globl tf_send_raw
.type tf_send_raw,%function
tf_send_raw:
    mov x3, #16384
    mov x4, #0
    mov x5, #0
    mov x8, #206
    svc #0
    ret
.size tf_send_raw,.-tf_send_raw
.section .note.GNU-stack,"",%progbits
