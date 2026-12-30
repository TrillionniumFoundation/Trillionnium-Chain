/* AArch64 syscall transport for the unchanged canonical NDN1 HIA protocol.
 * The 144-byte stat message is logical data: actual Linux AArch64 fstat writes
 * a separate 128-byte object. Only st_mode and signed st_blksize are mapped.
 * HIA owns path, action, errno and dirent decisions. This transport validates
 * each response and owns only a descriptor opened by this invocation.
 */
.text
.p2align 2
.hidden trnm_worker_task_directory_aarch64_step_v1
.global trnm_worker_task_directory_aarch64_hia_v1
.type trnm_worker_task_directory_aarch64_hia_v1, %function
.macro constant reg, value
    movz \reg, #((\value) & 65535)
    movk \reg, #(((\value) >> 16) & 65535), lsl #16
    movk \reg, #(((\value) >> 32) & 65535), lsl #32
    movk \reg, #(((\value) >> 48) & 65535), lsl #48
.endm
.macro expected slot, value
    ldr x9, [sp, #\slot]
    constant x10, \value
    cmp x9, x10
    b.ne .Ltd_contract
.endm
.macro phase value
    ldr w9, [x19, #4]
    cmp w9, #\value
    b.ne .Ltd_contract
.endm
.macro copy_header source
    ldp x9, x10, [\source, #0]
    stp x9, x10, [sp, #0]
    ldp x9, x10, [\source, #16]
    stp x9, x10, [sp, #16]
    ldp x9, x10, [\source, #32]
    stp x9, x10, [sp, #32]
    ldp x9, x10, [\source, #48]
    stp x9, x10, [sp, #48]
.endm
trnm_worker_task_directory_aarch64_hia_v1:
    sub sp, sp, #560
    add x17, sp, #480
    stp x29, x30, [x17, #0]
    stp x19, x20, [x17, #16]
    stp x21, x22, [x17, #32]
    stp x23, x24, [x17, #48]
    stp x25, x26, [x17, #64]
    add x29, sp, #480
    mov x19, x0
    mov x20, x1
    mov x21, x2
    stp x0, x1, [sp, #288]
    mov x9, #-1
    str x9, [sp, #304]
    cbz x19, .Ltd_contract
    cbz x21, .Ltd_contract
    cmp x20, #64
    b.lo .Ltd_contract
    ldr w22, [x19, #4]
    str x22, [sp, #312]
    ldp x9, x10, [x19, #8]
    stp x9, x10, [sp, #320]
    cbz w22, .Ltd_step
    cmp w22, #3
    b.eq .Ltd_step
    cmp w22, #5
    b.ne .Ltd_contract
.Ltd_step:
    mov x9, #-1
    stp x9, x9, [sp, #208]
    stp x9, x9, [sp, #224]
    stp x9, x9, [sp, #240]
    stp x9, x9, [sp, #256]
    stp x9, x9, [sp, #272]
    mov x0, x19
    mov x1, x20
    add x2, sp, #208
    mov x3, #80
    add x4, sp, #288
    mov x5, #0
    bl trnm_worker_task_directory_aarch64_step_v1
    cbnz w0, .Ltd_contract
    ldr x9, [sp, #208]
    cbz x9, .Ltd_done
    cmp x9, #1
    b.eq .Ltd_open
    cmp x9, #2
    b.eq .Ltd_stat
    cmp x9, #3
    b.eq .Ltd_read
    cmp x9, #4
    b.eq .Ltd_close
    b .Ltd_contract
.Ltd_open:
    cbnz w22, .Ltd_contract
    phase 0
    expected 216, 257
    expected 224, 0
    expected 232, 1
    expected 240, -1
    expected 248, 0
    expected 256, 0
    expected 264, 0
    expected 272, 591872
    expected 280, -100
    mov x0, #-100
    add x1, x19, #64
    constant x2, 542720
    mov x3, #0
    mov x8, #56
    svc #0
    str x0, [sp, #336]
    constant x9, 2147483647
    cmp x0, x9
    b.hi .Ltd_open_frame
    str x0, [sp, #304]
.Ltd_open_frame:
    copy_header x19
    mov w9, #1
    str w9, [sp, #4]
    ldr x9, [sp, #336]
    str x9, [sp, #40]
    mov x19, sp
    mov x20, #64
    b .Ltd_step
.Ltd_stat:
    cbnz w22, .Ltd_contract
    phase 1
    expected 216, 5
    expected 224, 0
    expected 232, 2
    ldr x23, [sp, #240]
    constant x9, 2147483647
    cmp x23, x9
    b.hi .Ltd_contract
    ldr x9, [sp, #304]
    cmp x23, x9
    b.ne .Ltd_contract
    ldr x9, [x19, #40]
    cmp x23, x9
    b.ne .Ltd_contract
    expected 248, 0
    expected 256, 0
    expected 264, 0
    expected 272, 0
    expected 280, 0
    add x9, sp, #64
    mov x10, #18
.Ltd_clear_wire:
    str xzr, [x9], #8
    subs x10, x10, #1
    b.ne .Ltd_clear_wire
    add x9, sp, #352
    mov x10, #16
.Ltd_clear_native:
    str xzr, [x9], #8
    subs x10, x10, #1
    b.ne .Ltd_clear_native
    str x23, [sp, #8]
    mov w9, #2
    str w9, [sp, #4]
    mov x0, x23
    add x1, sp, #352
    mov x8, #80
    svc #0
    str x0, [sp, #40]
    /* Preserve the complete syscall result. Failed stat keeps zero wire data. */
    cbnz x0, .Ltd_stat_frame
    ldr w9, [sp, #368]
    str w9, [sp, #88]
    ldrsw x9, [sp, #408]
    str x9, [sp, #120]
.Ltd_stat_frame:
    mov x19, sp
    mov x20, #208
    b .Ltd_step
.Ltd_read:
    cmp w22, #3
    b.ne .Ltd_contract
    ldr w9, [x19, #4]
    cmp w9, #3
    b.eq .Ltd_read_fields
    cmp w9, #4
    b.ne .Ltd_contract
.Ltd_read_fields:
    expected 216, 217
    expected 224, 0
    expected 232, 4
    ldr x23, [sp, #240]
    constant x9, 2147483647
    cmp x23, x9
    b.hi .Ltd_contract
    ldr x9, [sp, #320]
    cmp x23, x9
    b.ne .Ltd_contract
    ldr x9, [x19, #8]
    cmp x23, x9
    b.ne .Ltd_contract
    ldr x24, [sp, #248]
    ldr x9, [sp, #328]
    cmp x24, x9
    b.ne .Ltd_contract
    ldr x9, [x19, #16]
    cmp x24, x9
    b.ne .Ltd_contract
    mov x9, #32768
    cmp x24, x9
    b.lo .Ltd_contract
    mov x9, #1048576
    cmp x24, x9
    b.hi .Ltd_contract
    ldr x25, [sp, #256]
    ldr x9, [sp, #264]
    cmp x25, x9
    b.ne .Ltd_contract
    cmp x25, x24
    b.hi .Ltd_contract
    expected 272, 0
    expected 280, 0
    ldr w9, [x19, #4]
    cmp w9, #3
    b.ne .Ltd_read_previous_raw
    ldr x9, [x19, #32]
    cmp x25, x9
    b.ne .Ltd_contract
    b .Ltd_read_effect
.Ltd_read_previous_raw:
    ldr x9, [x19, #40]
    cmp x25, x9
    b.ne .Ltd_contract
    cbz x25, .Ltd_contract
.Ltd_read_effect:
    stp x25, x25, [x19, #24]
    mov w9, #4
    str w9, [x19, #4]
    mov x0, x23
    add x1, x19, #64
    mov x2, x24
    mov x8, #61
    svc #0
    str x0, [x19, #40]
    b .Ltd_step
.Ltd_close:
    expected 216, 3
    ldr x23, [sp, #240]
    constant x9, 2147483647
    cmp x23, x9
    b.hi .Ltd_contract
    ldr x9, [x19, #8]
    cmp x23, x9
    b.ne .Ltd_contract
    expected 248, 0
    expected 256, 0
    expected 264, 0
    expected 272, 0
    expected 280, 0
    cbz w22, .Ltd_cleanup_close
    cmp w22, #5
    b.ne .Ltd_contract
    phase 5
    expected 232, 6
    expected 224, 0
    ldr x9, [sp, #320]
    cmp x23, x9
    b.ne .Ltd_contract
    copy_header x19
    mov w9, #6
    str w9, [sp, #4]
    b .Ltd_close_effect
.Ltd_cleanup_close:
    phase 2
    expected 232, 7
    ldr x9, [sp, #304]
    cmp x23, x9
    b.ne .Ltd_contract
    ldr x9, [sp, #224]
    cmp x9, #1
    b.lo .Ltd_contract
    cmp x9, #4095
    b.hi .Ltd_contract
    str x9, [sp, #48]
    mov x9, #-1
    str x9, [sp, #304]
    mov w9, #7
    str w9, [sp, #4]
.Ltd_close_effect:
    mov x0, x23
    mov x8, #57
    svc #0
    str x0, [sp, #40]
    mov x19, sp
    mov x20, #64
    b .Ltd_step
.Ltd_done:
    expected 216, 0
    expected 232, 0
    ldr x26, [sp, #224]
    cbnz x26, .Ltd_done_error
    cbz w22, .Ltd_done_open
    cmp w22, #3
    b.eq .Ltd_done_name
    cmp w22, #5
    b.ne .Ltd_contract
    phase 6
    b .Ltd_done_empty_fields
.Ltd_done_open:
    phase 2
    ldr x9, [sp, #240]
    ldr x10, [sp, #304]
    cmp x9, x10
    b.ne .Ltd_contract
    constant x10, 2147483647
    cmp x9, x10
    b.hi .Ltd_contract
    ldr x9, [sp, #248]
    mov x10, #32768
    cmp x9, x10
    b.lo .Ltd_contract
    mov x10, #1048576
    cmp x9, x10
    b.hi .Ltd_contract
    expected 256, 0
    expected 264, 0
    expected 272, 0
    expected 280, 0
    mov x9, #-1
    str x9, [sp, #304]
    b .Ltd_publish
.Ltd_done_name:
    ldr w9, [x19, #4]
    cmp w9, #3
    b.eq .Ltd_done_name_fields
    cmp w9, #4
    b.ne .Ltd_contract
.Ltd_done_name_fields:
    ldr x9, [sp, #240]
    ldr x10, [sp, #320]
    cmp x9, x10
    b.ne .Ltd_contract
    ldr x24, [sp, #248]
    ldr x9, [sp, #328]
    cmp x24, x9
    b.ne .Ltd_contract
    ldr x25, [sp, #264]
    cmp x25, x24
    b.hi .Ltd_contract
    ldr x26, [sp, #256]
    cmp x26, x25
    b.hi .Ltd_contract
    ldr w9, [x19, #4]
    cmp w9, #3
    b.ne .Ltd_done_name_raw
    ldr x9, [x19, #32]
    cmp x25, x9
    b.ne .Ltd_contract
    ldr x9, [x19, #24]
    cmp x26, x9
    b.ls .Ltd_contract
    b .Ltd_done_name_range
.Ltd_done_name_raw:
    ldr x9, [x19, #40]
    cmp x25, x9
    b.ne .Ltd_contract
    cbz x25, .Ltd_contract
.Ltd_done_name_range:
    ldr x9, [sp, #272]
    cmp x9, #19
    b.lo .Ltd_contract
    ldr x10, [sp, #280]
    adds x9, x9, x10
    b.cs .Ltd_contract
    cmp x9, x26
    b.hs .Ltd_contract
    add x10, x19, #64
    ldrb w9, [x10, x9]
    cbnz w9, .Ltd_contract
    stp x26, x25, [x19, #24]
    stp xzr, xzr, [x19, #40]
    mov w9, #3
    str w9, [x19, #4]
.Ltd_publish:
    ldp x9, x10, [sp, #240]
    stp x9, x10, [x21, #0]
    ldp x9, x10, [sp, #256]
    stp x9, x10, [x21, #16]
    ldp x9, x10, [sp, #272]
    stp x9, x10, [x21, #32]
    mov x0, #0
    b .Ltd_return
.Ltd_done_error:
    cbz w22, .Ltd_open_error
    cmp w22, #3
    b.ne .Ltd_contract
    phase 4
    constant x9, 0x100000003
    cmp x26, x9
    b.eq .Ltd_validate_eos
    ldr x9, [x19, #40]
    neg x9, x9
    cmp x26, x9
    b.ne .Ltd_contract
    cmp x26, #2
    b.eq .Ltd_contract
    b .Ltd_validate_errno
.Ltd_validate_eos:
    ldr x9, [x19, #40]
    cbz x9, .Ltd_done_empty_fields
    mov x10, #-2
    cmp x9, x10
    b.ne .Ltd_contract
    b .Ltd_done_empty_fields
.Ltd_open_error:
    ldr w9, [x19, #4]
    cbz w9, .Ltd_open_path_error
    cmp w9, #1
    b.eq .Ltd_open_syscall_error
    cmp w9, #7
    b.ne .Ltd_contract
    ldr x9, [x19, #48]
    cmp x26, x9
    b.ne .Ltd_contract
    b .Ltd_validate_errno
.Ltd_open_syscall_error:
    ldr x9, [x19, #40]
    neg x9, x9
    cmp x26, x9
    b.ne .Ltd_contract
    b .Ltd_validate_errno
.Ltd_open_path_error:
    cmp x26, #2
    b.eq .Ltd_done_empty_fields
    constant x9, 0x100000002
    cmp x26, x9
    b.ne .Ltd_contract
    b .Ltd_done_empty_fields
.Ltd_validate_errno:
    cmp x26, #1
    b.lo .Ltd_contract
    cmp x26, #4095
    b.hi .Ltd_contract
.Ltd_done_empty_fields:
    expected 240, -1
    expected 248, 0
    expected 256, 0
    expected 264, 0
    expected 272, 0
    expected 280, 0
    ldr x0, [sp, #224]
    b .Ltd_return
.Ltd_contract:
    constant x0, 0x100000001
    ldr x9, [sp, #304]
    mov x10, #-1
    cmp x9, x10
    b.eq .Ltd_return
    str x0, [sp, #344]
    str x10, [sp, #304]
    mov x0, x9
    mov x8, #57
    svc #0
    ldr x0, [sp, #344]
.Ltd_return:
    add x17, sp, #480
    ldp x29, x30, [x17, #0]
    ldp x19, x20, [x17, #16]
    ldp x21, x22, [x17, #32]
    ldp x23, x24, [x17, #48]
    ldp x25, x26, [x17, #64]
    add sp, sp, #560
    ret
.size trnm_worker_task_directory_aarch64_hia_v1, .-trnm_worker_task_directory_aarch64_hia_v1
.section .note.GNU-stack, "", %progbits
