/* Exact u32 public ABI over the locked packed-status AArch64 borrowed entry.
 * No UTF-8, token, integer, sort, set or procfs operation occurs here.
 */
.text
.p2align 2
.global trnm_worker_proc_children_hia_v1
.type trnm_worker_proc_children_hia_v1, %function
trnm_worker_proc_children_hia_v1:
    mov x6, #1048576
    cmp x1, x6
    b.hi .Linput_limit
    /* The retained 1 MiB parser needs fewer than 1 MiB in either writable
     * span. A larger live caller span keeps its unused suffix unchanged. */
    cmp x3, x6
    csel x3, x3, x6, ls
    cmp x5, x6
    csel x5, x5, x6, ls
    stp x29, x30, [sp, #-16]!
    mov x29, sp
    bl trnm_worker_proc_children_borrowed_aarch64_v1
    lsr x1, x0, #32
    cbnz x1, .Lborrow_rejected
    ldp x29, x30, [sp], #16
    ret
.Lborrow_rejected:
    mov w0, #255
    ldp x29, x30, [sp], #16
    ret
.Linput_limit:
    mov w0, #100
    ret
.size trnm_worker_proc_children_hia_v1, .-trnm_worker_proc_children_hia_v1
.section .note.GNU-stack, "", %progbits
