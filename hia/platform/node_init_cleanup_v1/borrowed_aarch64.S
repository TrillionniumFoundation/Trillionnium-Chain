/* Chain NCL1 borrowed Rust-slice ABI, Linux AArch64 AAPCS64.
 * Separate from the retained upstream f0 1-MiB wrapper.
 * Empty ranges, including null/zero, are passed to unchanged Core.
 * Numeric geometry cannot authenticate allocations: callers must hold live,
 * properly sized shared/mutable Rust borrows for the entire synchronous call.
 */
.text
.p2align 2
.hidden trnm_node_init_cleanup_core_aarch64_v1
.hidden trnm_node_init_cleanup_step_hia_v1
.globl trnm_node_init_cleanup_step_hia_v1
.type trnm_node_init_cleanup_step_hia_v1,%function
trnm_node_init_cleanup_step_hia_v1:
    stp x29, x30, [sp, #-80]!
    mov x29, sp
    stp x0, x1, [sp, #16]
    stp x2, x3, [sp, #32]
    stp x4, x5, [sp, #48]
    str xzr, [sp, #64]
    /* Each nonempty range: Rust isize extent, nonnull, no address wrap. */
    ldp x9, x10, [sp, #16]
    tbnz x10, #63, .Lncl_abi_extent
    cbz x10, .Lncl_abi_output
    cbz x9, .Lncl_abi_null
    adds x11, x9, x10
    b.cs .Lncl_abi_address
.Lncl_abi_output:
    ldp x9, x10, [sp, #32]
    tbnz x10, #63, .Lncl_abi_extent
    cbz x10, .Lncl_abi_state
    cbz x9, .Lncl_abi_null
    adds x11, x9, x10
    b.cs .Lncl_abi_address
.Lncl_abi_state:
    ldp x9, x10, [sp, #48]
    tbnz x10, #63, .Lncl_abi_extent
    cbz x10, .Lncl_abi_input_output
    cbz x9, .Lncl_abi_null
    adds x11, x9, x10
    b.cs .Lncl_abi_address
    /* The shared input must not intersect either mutable range. */
.Lncl_abi_input_output:
    ldp x9, x10, [sp, #16]
    ldp x11, x12, [sp, #32]
    cbz x10, .Lncl_abi_input_state
    cbz x12, .Lncl_abi_input_state
    add x13, x9, x10
    cmp x13, x11
    b.ls .Lncl_abi_input_state
    add x14, x11, x12
    cmp x14, x9
    b.ls .Lncl_abi_input_state
    b .Lncl_abi_alias
.Lncl_abi_input_state:
    ldp x9, x10, [sp, #16]
    ldp x11, x12, [sp, #48]
    cbz x10, .Lncl_abi_output_state
    cbz x12, .Lncl_abi_output_state
    add x13, x9, x10
    cmp x13, x11
    b.ls .Lncl_abi_output_state
    add x14, x11, x12
    cmp x14, x9
    b.ls .Lncl_abi_output_state
    b .Lncl_abi_alias
.Lncl_abi_output_state:
    ldp x9, x10, [sp, #32]
    ldp x11, x12, [sp, #48]
    cbz x10, .Lncl_abi_core
    cbz x12, .Lncl_abi_core
    add x13, x9, x10
    cmp x13, x11
    b.ls .Lncl_abi_core
    add x14, x11, x12
    cmp x14, x9
    b.ls .Lncl_abi_core
    b .Lncl_abi_alias
.Lncl_abi_core:
    /* Fixed Core ABI: x0=&six u64 words, x1=&one result word. */
    add x0, sp, #16
    add x1, sp, #64
    bl trnm_node_init_cleanup_core_aarch64_v1
    ldr w0, [sp, #64]
    b .Lncl_abi_return
.Lncl_abi_extent:
    movz x0, #1, lsl #32
    b .Lncl_abi_return
.Lncl_abi_null:
    movz x0, #2, lsl #32
    b .Lncl_abi_return
.Lncl_abi_address:
    movz x0, #3, lsl #32
    b .Lncl_abi_return
.Lncl_abi_alias:
    movz x0, #4, lsl #32
.Lncl_abi_return:
    ldp x29, x30, [sp], #80
    ret
.size trnm_node_init_cleanup_step_hia_v1,.-trnm_node_init_cleanup_step_hia_v1
.section .note.GNU-stack,"",%progbits
