/* Linux AArch64 AAPCS64 syscall transport.
 * The unchanged HIA NIS1 state machine owns all I/O decisions.
 * Its protocol syscall tags remain 0 (read), 1 (write), and 74 (fsync).
 */
.text
.p2align 2

.globl trnm_node_init_write_sync_hia_v1
.type trnm_node_init_write_sync_hia_v1,%function
trnm_node_init_write_sync_hia_v1:
    mov x3, xzr
    mov w4, wzr
    b trnm_node_init_io_transport_v1
.size trnm_node_init_write_sync_hia_v1,.-trnm_node_init_write_sync_hia_v1

.globl trnm_node_init_read_prefix_hia_v1
.type trnm_node_init_read_prefix_hia_v1,%function
trnm_node_init_read_prefix_hia_v1:
    mov w4, #1
    b trnm_node_init_io_transport_v1
.size trnm_node_init_read_prefix_hia_v1,.-trnm_node_init_read_prefix_hia_v1

.globl trnm_node_init_sync_hia_v1
.type trnm_node_init_sync_hia_v1,%function
trnm_node_init_sync_hia_v1:
    mov x1, xzr
    mov x2, xzr
    mov x3, xzr
    mov w4, #2
    b trnm_node_init_io_transport_v1
.size trnm_node_init_sync_hia_v1,.-trnm_node_init_sync_hia_v1

.type trnm_node_init_io_transport_v1,%function
trnm_node_init_io_transport_v1:
    stp x29, x30, [sp, #-144]!
    mov x29, sp
    stp x19, x20, [sp, #16]
    stp x21, x22, [sp, #32]
    sxtw x19, w0
    mov x20, x1
    mov x21, x3
    stp xzr, xzr, [sp, #48]
    stp xzr, xzr, [sp, #64]
    mov w9, #0x494e
    movk w9, #0x3153, lsl #16
    str w9, [sp, #48]
    strb w4, [sp, #52]
    str x2, [sp, #56]
.Lnio_step:
    add x0, sp, #48
    mov x1, #32
    add x2, sp, #80
    mov x3, #48
    add x4, sp, #128
    mov x5, xzr
    bl trnm_node_init_io_step_hia_v1
    cbnz x0, .Lnio_contract
    ldr x9, [sp, #80]
    cmp x9, #3
    b.eq .Lnio_done
    cmp x9, #1
    b.eq .Lnio_syscall
    cmp x9, #2
    b.ne .Lnio_contract
.Lnio_syscall:
    strb w9, [sp, #53]
    ldr x10, [sp, #96]
    str x10, [sp, #64]
    ldr x8, [sp, #104]
    cmp x8, #0
    b.eq .Lnio_read
    cmp x8, #1
    b.eq .Lnio_write
    cmp x8, #74
    b.ne .Lnio_contract
    mov x8, #82
    b .Lnio_invoke
.Lnio_read:
    mov x8, #63
    b .Lnio_invoke
.Lnio_write:
    mov x8, #64
.Lnio_invoke:
    mov x0, x19
    ldr x1, [sp, #112]
    add x1, x20, x1
    ldr x2, [sp, #120]
    svc #0
    str x0, [sp, #72]
    b .Lnio_step
.Lnio_done:
    ldr x0, [sp, #88]
    cbnz x0, .Lnio_return
    cbz x21, .Lnio_return
    ldr x9, [sp, #96]
    str x9, [x21]
    b .Lnio_return
.Lnio_contract:
    mov x0, #1
    movk x0, #1, lsl #32
.Lnio_return:
    ldp x21, x22, [sp, #32]
    ldp x19, x20, [sp, #16]
    ldp x29, x30, [sp], #144
    ret
.size trnm_node_init_io_transport_v1,.-trnm_node_init_io_transport_v1
.section .note.GNU-stack,"",%progbits
