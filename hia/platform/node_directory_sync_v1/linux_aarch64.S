/* Linux AArch64 AAPCS64 transport for the unchanged NDS1 action protocol.
 * HIA owns validation, retries, primary-error choice and descriptor lifetime.
 * Protocol numbers 257/74/3 map only to openat/fsync/close (56/82/57).
 * Every raw signed kernel result is returned unchanged to the next HIA step.
 */
.text
.p2align 2
.hidden trnm_node_directory_sync_step_hia_v1
.globl trnm_node_directory_sync_hia_v1
.type trnm_node_directory_sync_hia_v1,%function
trnm_node_directory_sync_hia_v1:
    stp x29, x30, [sp, #-128]!
    mov x29, sp
    stp x19, x20, [sp, #16]
    mov x19, x0
    mov x20, x1
    /* state[32] at sp+32, action[64] at sp+64; SP stays 16-byte aligned. */
    stp xzr, xzr, [sp, #32]
    stp xzr, xzr, [sp, #48]
.Lnds1_step:
    mov x0, x19
    mov x1, x20
    add x2, sp, #64
    mov x3, #64
    add x4, sp, #32
    mov x5, #32
    bl trnm_node_directory_sync_step_hia_v1
    /* Full-width zero is required, including the direct ABI status word. */
    cbnz x0, .Lnds1_contract
    ldr x9, [sp, #64]
    cbz x9, .Lnds1_done
    cmp x9, #1
    b.ne .Lnds1_contract
    ldr x9, [sp, #88]
    cmp x9, #15
    b.hi .Lnds1_contract
    ldp x0, x1, [sp, #96]
    ldp x2, x3, [sp, #112]
    tbz x9, #0, .Lnds1_arg1
    cmp x0, x20
    b.hs .Lnds1_contract
    add x0, x19, x0
.Lnds1_arg1:
    tbz x9, #1, .Lnds1_arg2
    cmp x1, x20
    b.hs .Lnds1_contract
    add x1, x19, x1
.Lnds1_arg2:
    tbz x9, #2, .Lnds1_arg3
    cmp x2, x20
    b.hs .Lnds1_contract
    add x2, x19, x2
.Lnds1_arg3:
    tbz x9, #3, .Lnds1_number
    cmp x3, x20
    b.hs .Lnds1_contract
    add x3, x19, x3
.Lnds1_number:
    ldr x8, [sp, #80]
    cmp x8, #257
    b.eq .Lnds1_openat
    cmp x8, #74
    b.eq .Lnds1_fsync
    cmp x8, #3
    b.ne .Lnds1_contract
    mov x8, #57
    b .Lnds1_syscall
.Lnds1_openat:
    mov x8, #56
    b .Lnds1_syscall
.Lnds1_fsync:
    mov x8, #82
.Lnds1_syscall:
    svc #0
    str x0, [sp, #40]
    b .Lnds1_step
.Lnds1_done:
    ldr x0, [sp, #72]
    b .Lnds1_return
.Lnds1_contract:
    movz x0, #1
    movk x0, #1, lsl #32
.Lnds1_return:
    ldp x19, x20, [sp, #16]
    ldp x29, x30, [sp], #128
    ret
.size trnm_node_directory_sync_hia_v1,.-trnm_node_directory_sync_hia_v1
.section .note.GNU-stack,"",%progbits
