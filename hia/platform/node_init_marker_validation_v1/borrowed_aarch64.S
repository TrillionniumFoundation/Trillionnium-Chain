/* Chain marker validator borrowed Rust-slice ABI, Linux AArch64 AAPCS64.
 * Separate from the retained upstream f0 1-MiB wrapper.
 * Empty ranges, including null/zero, are passed to unchanged Core.
 * Numeric geometry cannot authenticate allocations: callers must hold live,
 * properly sized shared/mutable Rust borrows for the entire synchronous call.
 */
.text
.p2align 2
.hidden trnm_node_init_marker_core_aarch64_v1
.hidden trnm_node_init_marker_validate_hia_v1
.globl trnm_node_init_marker_validate_hia_v1
.type trnm_node_init_marker_validate_hia_v1,%function
trnm_node_init_marker_validate_hia_v1:
    stp x29, x30, [sp, #-80]!
    mov x29, sp
    stp x0, x1, [sp, #16]
    stp x2, x3, [sp, #32]
    stp x4, x5, [sp, #48]
    str xzr, [sp, #64]
    /* Each nonempty range: Rust isize extent, nonnull, no address wrap. */
    ldp x9, x10, [sp, #16]
    tbnz x10, #63, .Lnm_abi_extent
    cbz x10, .Lnm_abi_output
    cbz x9, .Lnm_abi_null
    adds x11, x9, x10
    b.cs .Lnm_abi_address
.Lnm_abi_output:
    ldp x9, x10, [sp, #32]
    tbnz x10, #63, .Lnm_abi_extent
    cbz x10, .Lnm_abi_state
    cbz x9, .Lnm_abi_null
    adds x11, x9, x10
    b.cs .Lnm_abi_address
.Lnm_abi_state:
    ldp x9, x10, [sp, #48]
    tbnz x10, #63, .Lnm_abi_extent
    cbz x10, .Lnm_abi_input_output
    cbz x9, .Lnm_abi_null
    adds x11, x9, x10
    b.cs .Lnm_abi_address
    /* The shared input must not intersect either mutable range. */
.Lnm_abi_input_output:
    ldp x9, x10, [sp, #16]
    ldp x11, x12, [sp, #32]
    cbz x10, .Lnm_abi_input_state
    cbz x12, .Lnm_abi_input_state
    add x13, x9, x10
    cmp x13, x11
    b.ls .Lnm_abi_input_state
    add x14, x11, x12
    cmp x14, x9
    b.ls .Lnm_abi_input_state
    b .Lnm_abi_alias
.Lnm_abi_input_state:
    ldp x9, x10, [sp, #16]
    ldp x11, x12, [sp, #48]
    cbz x10, .Lnm_abi_output_state
    cbz x12, .Lnm_abi_output_state
    add x13, x9, x10
    cmp x13, x11
    b.ls .Lnm_abi_output_state
    add x14, x11, x12
    cmp x14, x9
    b.ls .Lnm_abi_output_state
    b .Lnm_abi_alias
.Lnm_abi_output_state:
    ldp x9, x10, [sp, #32]
    ldp x11, x12, [sp, #48]
    cbz x10, .Lnm_abi_core
    cbz x12, .Lnm_abi_core
    add x13, x9, x10
    cmp x13, x11
    b.ls .Lnm_abi_core
    add x14, x11, x12
    cmp x14, x9
    b.ls .Lnm_abi_core
    b .Lnm_abi_alias
.Lnm_abi_core:
    /* Fixed Core ABI: x0=&six u64 words, x1=&one result word. */
    add x0, sp, #16
    add x1, sp, #64
    bl trnm_node_init_marker_core_aarch64_v1
    ldr w0, [sp, #64]
    b .Lnm_abi_return
.Lnm_abi_extent:
    movz x0, #1, lsl #32
    b .Lnm_abi_return
.Lnm_abi_null:
    movz x0, #2, lsl #32
    b .Lnm_abi_return
.Lnm_abi_address:
    movz x0, #3, lsl #32
    b .Lnm_abi_return
.Lnm_abi_alias:
    movz x0, #4, lsl #32
.Lnm_abi_return:
    ldp x29, x30, [sp], #80
    ret
.size trnm_node_init_marker_validate_hia_v1,.-trnm_node_init_marker_validate_hia_v1
.section .note.GNU-stack,"",%progbits
