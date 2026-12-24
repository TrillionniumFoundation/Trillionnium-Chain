/* Linux AArch64 AAPCS64 transport for unchanged NCL1 HIA decisions.
 * Protocol tags 87/257/74/3 mean unlink/openat/fsync/close.
 * unlink is expressed as unlinkat(AT_FDCWD, path, 0).
 */
.text
.p2align 2
.hidden trnm_node_init_cleanup_step_hia_v1
.globl trnm_node_init_cleanup_hia_v1
.type trnm_node_init_cleanup_hia_v1,%function
trnm_node_init_cleanup_hia_v1:
    stp x29, x30, [sp, #-128]!
    mov x29, sp
    stp x19, x20, [sp, #16]
    mov x19, x0
    mov x20, x1
    stp xzr, xzr, [sp, #32]
    stp xzr, xzr, [sp, #48]
.Lncl_step:
    mov x0, x19
    mov x1, x20
    add x2, sp, #64
    mov x3, #64
    add x4, sp, #32
    mov x5, #32
    bl trnm_node_init_cleanup_step_hia_v1
    cbnz x0, .Lncl_contract
    ldr x9, [sp, #64]
    cbz x9, .Lncl_done
    cmp x9, #1
    b.ne .Lncl_contract
    ldr x9, [sp, #88]
    cmp x9, #15
    b.hi .Lncl_contract
    ldp x0, x1, [sp, #96]
    ldp x2, x3, [sp, #112]
    tbz x9, #0, .Lncl_arg1
    cmp x0, x20
    b.hs .Lncl_contract
    add x0, x19, x0
.Lncl_arg1:
    tbz x9, #1, .Lncl_arg2
    cmp x1, x20
    b.hs .Lncl_contract
    add x1, x19, x1
.Lncl_arg2:
    tbz x9, #2, .Lncl_arg3
    cmp x2, x20
    b.hs .Lncl_contract
    add x2, x19, x2
.Lncl_arg3:
    tbz x9, #3, .Lncl_syscall
    cmp x3, x20
    b.hs .Lncl_contract
    add x3, x19, x3
.Lncl_syscall:
    ldr x8, [sp, #80]
    cmp x8, #87
    b.eq .Lncl_unlink
    cmp x8, #257
    b.eq .Lncl_openat
    cmp x8, #74
    b.eq .Lncl_fsync
    cmp x8, #3
    b.ne .Lncl_contract
    mov x8, #57
    b .Lncl_invoke
.Lncl_unlink:
    mov x1, x0
    mov x0, #-100
    mov x2, xzr
    mov x8, #35
    b .Lncl_invoke
.Lncl_openat:
    mov x8, #56
    b .Lncl_invoke
.Lncl_fsync:
    mov x8, #82
.Lncl_invoke:
    svc #0
    str x0, [sp, #40]
    b .Lncl_step
.Lncl_done:
    ldr x0, [sp, #72]
    b .Lncl_return
.Lncl_contract:
    mov x0, #1
    movk x0, #1, lsl #32
.Lncl_return:
    ldp x19, x20, [sp, #16]
    ldp x29, x30, [sp], #128
    ret
.size trnm_node_init_cleanup_hia_v1,.-trnm_node_init_cleanup_hia_v1
.section .note.GNU-stack,"",%progbits
