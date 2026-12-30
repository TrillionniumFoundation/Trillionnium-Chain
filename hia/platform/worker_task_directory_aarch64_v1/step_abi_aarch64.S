/* Six-argument canonical NDN1 step ABI over four bounded AArch64 loans.
 * Original full ranges are checked once. HIA requests read-only path windows;
 * no byte, terminator, directory record or errno decision is made here.
 */
.text
.p2align 2
.hidden trnm_worker_task_directory_aarch64_borrowed_v1
.global trnm_worker_task_directory_aarch64_step_v1
.type trnm_worker_task_directory_aarch64_step_v1, %function
trnm_worker_task_directory_aarch64_step_v1:
    sub sp, sp, #304
    stp x29, x30, [sp, #224]
    stp x19, x20, [sp, #240]
    stp x21, x22, [sp, #256]
    stp x23, x24, [sp, #272]
    stp x25, x26, [sp, #288]
    add x29, sp, #224
    mov x19, x0
    mov x20, x1
    mov x21, x2
    mov x22, x3
    mov x23, x4
    mov x24, x5
    cbz x20, .Ltd_abi_input_empty
    cbz x19, .Ltd_abi_bad
    adds x9, x19, x20
    b.cs .Ltd_abi_bad
    str x9, [sp, #184]
.Ltd_abi_input_empty:
    cbz x22, .Ltd_abi_output_empty
    cbz x21, .Ltd_abi_bad
    adds x9, x21, x22
    b.cs .Ltd_abi_bad
    str x9, [sp, #192]
.Ltd_abi_output_empty:
    cbz x24, .Ltd_abi_scratch_empty
    cbz x23, .Ltd_abi_bad
    adds x9, x23, x24
    b.cs .Ltd_abi_bad
    str x9, [sp, #200]
.Ltd_abi_scratch_empty:
    cbz x20, .Ltd_abi_mut_alias
    cbz x22, .Ltd_abi_input_scratch
    ldr x9, [sp, #192]
    cmp x19, x9
    b.hs .Ltd_abi_input_scratch
    ldr x9, [sp, #184]
    cmp x21, x9
    b.lo .Ltd_abi_bad
.Ltd_abi_input_scratch:
    cbz x24, .Ltd_abi_mut_alias
    ldr x9, [sp, #200]
    cmp x19, x9
    b.hs .Ltd_abi_mut_alias
    ldr x9, [sp, #184]
    cmp x23, x9
    b.lo .Ltd_abi_bad
.Ltd_abi_mut_alias:
    cbz x22, .Ltd_abi_header
    cbz x24, .Ltd_abi_header
    ldr x9, [sp, #200]
    cmp x21, x9
    b.hs .Ltd_abi_header
    ldr x9, [sp, #192]
    cmp x23, x9
    b.lo .Ltd_abi_bad
.Ltd_abi_header:
    stp xzr, xzr, [sp, #0]
    stp xzr, xzr, [sp, #16]
    stp xzr, xzr, [sp, #32]
    stp xzr, xzr, [sp, #48]
    stp xzr, xzr, [sp, #64]
    stp xzr, xzr, [sp, #80]
    mov x9, #64
    cmp x20, x9
    csel x10, x20, x9, lo
    mov x11, #0
    mov x12, sp
.Ltd_abi_copy_header:
    cmp x11, x10
    b.hs .Ltd_abi_initial_window
    ldrb w13, [x19, x11]
    strb w13, [x12, x11]
    add x11, x11, #1
    b .Ltd_abi_copy_header
.Ltd_abi_initial_window:
    str x20, [sp, #64]
    str x9, [sp, #88]
    add x25, x19, x10
    sub x26, x20, x10
    mov x9, #1048576
    cmp x26, x9
    csel x26, x26, x9, ls
.Ltd_abi_call:
    mov x9, #-1
    stp x9, x9, [sp, #96]
    stp x9, x9, [sp, #112]
    stp x9, x9, [sp, #128]
    stp x9, x9, [sp, #144]
    stp x9, x9, [sp, #160]
    mov x0, sp
    mov x1, #96
    mov x2, x25
    mov x3, x26
    add x4, sp, #96
    mov x5, #80
    add x6, sp, #176
    mov x7, #0
    bl trnm_worker_task_directory_aarch64_borrowed_v1
    lsr x9, x0, #32
    cbnz x9, .Ltd_abi_bad
    cbz w0, .Ltd_abi_final
    cmp w0, #1
    b.eq .Ltd_abi_window
    mov w9, #-1
    cmp w0, w9
    b.eq .Ltd_abi_return
    sub w9, w9, #1
    cmp w0, w9
    b.eq .Ltd_abi_return
    b .Ltd_abi_bad
.Ltd_abi_window:
    ldr x9, [sp, #96]
    movz x10, #0x4731
    movk x10, #0x5444, lsl #16
    cmp x9, x10
    b.ne .Ltd_abi_bad
    ldp x9, x10, [sp, #136]
    orr x9, x9, x10
    ldp x10, x11, [sp, #152]
    orr x9, x9, x10
    orr x9, x9, x11
    ldr x10, [sp, #168]
    orr x9, x9, x10
    cbnz x9, .Ltd_abi_bad
    ldr x9, [sp, #104]
    ldr x10, [sp, #112]
    ldr x26, [sp, #120]
    ldr x11, [sp, #128]
    cmp x10, #64
    b.lo .Ltd_abi_bad
    cmp x10, x20
    b.hi .Ltd_abi_bad
    sub x12, x20, x10
    cmp x26, x12
    b.hi .Ltd_abi_bad
    cbz x26, .Ltd_abi_bad
    mov x12, #1048576
    cmp x26, x12
    b.hi .Ltd_abi_bad
    cmp x9, #1
    b.eq .Ltd_abi_last_window
    cmp x9, #2
    b.ne .Ltd_abi_bad
    add x12, x11, #64
    cmp x12, x10
    b.ne .Ltd_abi_bad
    ldr x12, [sp, #72]
    cmp x12, #1
    b.eq .Ltd_abi_first_scan
    cmp x12, #2
    b.ne .Ltd_abi_bad
    ldr x12, [sp, #80]
    cmp x11, x12
    b.ls .Ltd_abi_bad
    b .Ltd_abi_accept_window
.Ltd_abi_first_scan:
    cbnz x11, .Ltd_abi_bad
    b .Ltd_abi_accept_window
.Ltd_abi_last_window:
    ldr x12, [sp, #72]
    cbnz x12, .Ltd_abi_bad
    cbnz x11, .Ltd_abi_bad
    cmp x26, #1
    b.ne .Ltd_abi_bad
    sub x12, x20, #1
    cmp x10, x12
    b.ne .Ltd_abi_bad
.Ltd_abi_accept_window:
    str x9, [sp, #72]
    str x11, [sp, #80]
    str x10, [sp, #88]
    add x25, x19, x10
    b .Ltd_abi_call
.Ltd_abi_final:
    cmp x22, #80
    b.lo .Ltd_abi_short
    ldp x9, x10, [sp, #96]
    stp x9, x10, [x21, #0]
    ldp x9, x10, [sp, #112]
    stp x9, x10, [x21, #16]
    ldp x9, x10, [sp, #128]
    stp x9, x10, [x21, #32]
    ldp x9, x10, [sp, #144]
    stp x9, x10, [x21, #48]
    ldp x9, x10, [sp, #160]
    stp x9, x10, [x21, #64]
    mov w0, #0
    b .Ltd_abi_return
.Ltd_abi_short:
    mov w0, #-2
    b .Ltd_abi_return
.Ltd_abi_bad:
    mov w0, #-1
.Ltd_abi_return:
    ldp x29, x30, [sp, #224]
    ldp x19, x20, [sp, #240]
    ldp x21, x22, [sp, #256]
    ldp x23, x24, [sp, #272]
    ldp x25, x26, [sp, #288]
    add sp, sp, #304
    ret
.size trnm_worker_task_directory_aarch64_step_v1, .-trnm_worker_task_directory_aarch64_step_v1
.section .note.GNU-stack, "", %progbits
