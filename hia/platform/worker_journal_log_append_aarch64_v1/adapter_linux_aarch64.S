/* Linux AArch64 Event/Progress transaction around the original HIA encoder
 * and the single shared Ack append/Reader owner. Platform ISA is explicit. */
.text
.p2align 2
.macro WJLA_CONST reg,value
 movz \reg,#((\value)&0xffff)
 movk \reg,#(((\value)>>16)&0xffff),lsl #16
 movk \reg,#(((\value)>>32)&0xffff),lsl #32
 movk \reg,#(((\value)>>48)&0xffff),lsl #48
.endm
.macro WJLA_SAVE frame
 sub sp,sp,#\frame
 add x17,sp,#(\frame-96)
 stp x19,x20,[x17]
 stp x21,x22,[x17,#16]
 stp x23,x24,[x17,#32]
 stp x25,x26,[x17,#48]
 stp x27,x28,[x17,#64]
 stp x29,x30,[x17,#80]
.endm
.macro WJLA_RESTORE frame
 add x17,sp,#(\frame-96)
 ldp x19,x20,[x17]
 ldp x21,x22,[x17,#16]
 ldp x23,x24,[x17,#32]
 ldp x25,x26,[x17,#48]
 ldp x27,x28,[x17,#64]
 ldp x29,x30,[x17,#80]
 add sp,sp,#\frame
 ret
.endm
.set LOG_APPEND_MAGIC,0x00313050414c4a57
.set LOG_JSON_MAGIC,0x31304a474f4c4a57
.globl trnm_worker_journal_log_append_event_v1
.type trnm_worker_journal_log_append_event_v1,%function
trnm_worker_journal_log_append_event_v1:
 mov x5,#1
 b wjla_common
.size trnm_worker_journal_log_append_event_v1,.-trnm_worker_journal_log_append_event_v1

.globl trnm_worker_journal_log_append_progress_v1
.type trnm_worker_journal_log_append_progress_v1,%function
trnm_worker_journal_log_append_progress_v1:
 mov x5,#2
 b wjla_common
.size trnm_worker_journal_log_append_progress_v1,.-trnm_worker_journal_log_append_progress_v1

wjla_common:
 cbz x4,wjla_initial_abi
 tbnz x1,#63,wjla_initial_abi
 tbnz x3,#63,wjla_initial_abi
 cbnz x0,wjla_path_ok
 cbnz x1,wjla_initial_abi
wjla_path_ok:
 cbnz x2,wjla_record_ok
 cbnz x3,wjla_initial_abi
wjla_record_ok:
 WJLA_SAVE 336
 stp x0,x1,[sp]
 stp x2,x3,[sp,#16]
 stp x4,x5,[sp,#32]
 stp xzr,xzr,[sp,#48]
 str xzr,[sp,#64]
 stp xzr,xzr,[x4]
 stp xzr,xzr,[x4,#16]
 stp xzr,xzr,[x4,#32]
 stp xzr,xzr,[x4,#48]
 stp xzr,xzr,[x4,#64]
 stp xzr,xzr,[x4,#80]
 WJLA_CONST x9,LOG_APPEND_MAGIC
 str x9,[x4]
 mov x9,#1
 str x9,[x4,#8]
 /* Original kind admission occurs before encoding and all file effects. */
 cmp x3,#24
 b.lo wjla_bad_record
 ldr x9,[x2,#16]
 cmp x9,x5
 b.ne wjla_bad_record
 /* Preserve the original signed checked multiply/add allocation boundary. */
 mov x9,#6
 mul x10,x3,x9
 smulh x11,x3,x9
 cmp x11,x10,asr #63
 b.ne wjla_allocation_capacity
 adds x10,x10,#1024
 b.vs wjla_allocation_capacity
 str x10,[sp,#56]
 mov x0,#0
 mov x1,x10
 mov x2,#3
 mov x3,#0x22
 mov x4,#-1
 mov x5,#0
 mov x8,#222
 svc #0
 cmn x0,#4095
 b.cs wjla_allocation_errno
 str x0,[sp,#48]
 mov x2,x0
 ldp x0,x1,[sp,#16]
 ldr x3,[sp,#56]
 add x4,sp,#96
 mov x5,#128
 bl wjla_encode_hia
 cbnz x0,wjla_encode_error
 ldr x9,[sp,#48]
 WJLA_CONST x10,LOG_JSON_MAGIC
 ldr x11,[x9]
 cmp x11,x10
 b.ne wjla_invariant
 ldr x10,[sp,#56]
 sub x10,x10,#16
 ldr x3,[x9,#8]
 cmp x3,x10
 b.hi wjla_invariant
 ldr x4,[sp,#32]
 str x3,[x4,#16]
 mov x10,#2
 str x10,[x4,#8]
 /* Complete JSON precedes every append capacity or filesystem decision. */
 ldp x0,x1,[sp]
 add x2,x9,#16
 add x4,x4,#32
 bl trnm_worker_journal_append_v1
 b wjla_cleanup
wjla_bad_record:
 mov x0,#102
wjla_encode_error:
 ldr x9,[sp,#32]
 str x0,[x9,#24]
 lsr x10,x0,#32
 cbnz x10,wjla_invariant
 cmp w0,#102
 b.eq wjla_encode_status
 cmp w0,#103
 b.ne wjla_invariant
wjla_encode_status:
 WJLA_CONST x9,0xa00000000
 orr x0,x0,x9
 b wjla_cleanup
wjla_invariant:
 WJLA_CONST x0,0x400000002
 b wjla_cleanup
wjla_allocation_capacity:
 WJLA_CONST x0,0x50000000c
 b wjla_cleanup
wjla_allocation_errno:
 neg x0,x0
 WJLA_CONST x9,0x500000000
 orr x0,x0,x9
wjla_cleanup:
 str x0,[sp,#64]
 ldr x0,[sp,#48]
 cbz x0,wjla_return
 ldr x1,[sp,#56]
 mov x8,#215
 svc #0
wjla_return:
 ldr x0,[sp,#64]
 WJLA_RESTORE 336
wjla_initial_abi:
 WJLA_CONST x0,0x400000001
 ret

/* Immutable borrowed frame and strings, one exclusive 96-byte result.
 * All shape and overlap refusals precede the first caller-visible write. */
.globl trnm_worker_journal_append_log_borrowed_v1
.type trnm_worker_journal_append_log_borrowed_v1,%function
trnm_worker_journal_append_log_borrowed_v1:
 cbz x4,wjla_initial_abi
 cbz x2,wjla_initial_abi
 cmp x3,#128
 b.ne wjla_initial_abi
 tbnz x1,#63,wjla_initial_abi
 cbnz x0,wjla_borrowed_path_pointer
 cbnz x1,wjla_initial_abi
wjla_borrowed_path_pointer:
 WJLA_SAVE 192
 stp x0,x1,[sp]
 str x2,[sp,#16]
 str x4,[sp,#32]
 stp xzr,xzr,[sp,#40]
 adds x19,x4,#96
 b.cs wjla_borrowed_bad_frame
 adds x9,x2,#128
 b.cs wjla_borrowed_bad_frame
 cmp x2,x19
 b.hs wjla_borrowed_frame_disjoint
 cmp x4,x9
 b.lo wjla_borrowed_bad_frame
wjla_borrowed_frame_disjoint:
 cbz x1,wjla_borrowed_path_disjoint
 adds x9,x0,x1
 b.cs wjla_borrowed_bad_frame
 cmp x0,x19
 b.hs wjla_borrowed_path_disjoint
 cmp x4,x9
 b.lo wjla_borrowed_bad_frame
wjla_borrowed_path_disjoint:
 WJLA_CONST x9,0x00313042464c4a57
 ldr x10,[x2]
 cmp x10,x9
 b.ne wjla_borrowed_bad_frame
 ldr x9,[x2,#8]
 cmp x9,#128
 b.ne wjla_borrowed_bad_frame
 ldr x9,[x2,#16]
 cmp x9,#1
 b.lo wjla_borrowed_bad_frame
 cmp x9,#2
 b.hi wjla_borrowed_bad_frame
 str x9,[sp,#24]
 mov x10,#4
 str x10,[sp,#64]
 cmp x9,#2
 b.ne wjla_borrowed_event_rc
 ldp x9,x10,[x2,#48]
 orr x9,x9,x10
 ldp x10,x11,[x2,#112]
 orr x9,x9,x10
 orr x9,x9,x11
 cbnz x9,wjla_borrowed_bad_frame
 mov x10,#3
 str x10,[sp,#64]
 b wjla_borrowed_fields
wjla_borrowed_event_rc:
 ldr x9,[x2,#48]
 lsr x9,x9,#32
 cbnz x9,wjla_borrowed_bad_frame
 ldr x9,[x2,#56]
 lsr x9,x9,#32
 cbnz x9,wjla_borrowed_bad_frame
wjla_borrowed_fields:
 add x20,x2,#64
 ldr x21,[sp,#64]
wjla_borrowed_validate_field:
 ldr x10,[x20,#8]
 tbnz x10,#63,wjla_borrowed_bad_frame
 cbz x10,wjla_borrowed_next_field
 ldr x9,[x20]
 cbz x9,wjla_borrowed_bad_frame
 adds x11,x9,x10
 b.cs wjla_borrowed_bad_frame
 cmp x9,x19
 b.hs wjla_borrowed_next_field
 cmp x4,x11
 b.lo wjla_borrowed_bad_frame
wjla_borrowed_next_field:
 add x20,x20,#16
 subs x21,x21,#1
 b.ne wjla_borrowed_validate_field
 stp xzr,xzr,[x4]
 stp xzr,xzr,[x4,#16]
 stp xzr,xzr,[x4,#32]
 stp xzr,xzr,[x4,#48]
 stp xzr,xzr,[x4,#64]
 stp xzr,xzr,[x4,#80]
 WJLA_CONST x9,LOG_APPEND_MAGIC
 str x9,[x4]
 mov x9,#1
 str x9,[x4,#8]
 /* Supplied timestamps are copied in full; this owner never reads a clock. */
 ldr x2,[sp,#16]
 add x20,x2,#64
 ldr x21,[sp,#64]
 mov x9,#256
wjla_borrowed_sum:
 ldr x10,[x20,#8]
 adds x9,x9,x10
 b.vs wjla_borrowed_capacity
 add x20,x20,#16
 subs x21,x21,#1
 b.ne wjla_borrowed_sum
 str x9,[sp,#40]
 mov x0,#0
 mov x1,x9
 mov x2,#3
 mov x3,#0x22
 mov x4,#-1
 mov x5,#0
 mov x8,#222
 svc #0
 cmn x0,#4095
 b.cs wjla_borrowed_errno
 str x0,[sp,#48]
 mov x9,x0
 mov x10,#16
wjla_borrowed_zero_header:
 stp xzr,xzr,[x9],#16
 subs x10,x10,#1
 b.ne wjla_borrowed_zero_header
 ldr x2,[sp,#48]
 WJLA_CONST x9,0x313052474f4c4a57
 str x9,[x2]
 ldr x9,[sp,#40]
 str x9,[x2,#8]
 ldr x9,[sp,#24]
 str x9,[x2,#16]
 ldr x1,[sp,#16]
 ldp x9,x10,[x1,#48]
 stp x9,x10,[x2,#24]
 ldp x9,x10,[x1,#24]
 stp x9,x10,[x2,#96]
 ldr x9,[x1,#40]
 str x9,[x2,#112]
 mov x9,#15
 ldr x10,[sp,#24]
 cmp x10,#1
 b.eq wjla_borrowed_mask
 mov x9,#7
wjla_borrowed_mask:
 str x9,[x2,#120]
 add x20,x1,#64
 add x21,x2,#128
 add x22,x2,#256
 mov x23,#0
 ldr x24,[sp,#64]
wjla_borrowed_copy:
 str x23,[x21]
 ldp x9,x10,[x20]
 str x10,[x21,#8]
 add x23,x23,x10
wjla_borrowed_copy_byte:
 cbz x10,wjla_borrowed_copied_field
 ldrb w11,[x9],#1
 strb w11,[x22],#1
 sub x10,x10,#1
 b wjla_borrowed_copy_byte
wjla_borrowed_copied_field:
 add x20,x20,#16
 add x21,x21,#16
 subs x24,x24,#1
 b.ne wjla_borrowed_copy
 ldr x2,[sp,#48]
 str x23,[x2,#224]
 ldp x0,x1,[sp]
 ldr x3,[sp,#40]
 ldr x4,[sp,#32]
 ldr x5,[sp,#24]
 bl wjla_common
 b wjla_borrowed_cleanup
wjla_borrowed_bad_frame:
 WJLA_CONST x0,0x400000001
 b wjla_borrowed_cleanup
wjla_borrowed_capacity:
 WJLA_CONST x0,0x50000000c
 b wjla_borrowed_cleanup
wjla_borrowed_errno:
 neg x0,x0
 WJLA_CONST x9,0x500000000
 orr x0,x0,x9
wjla_borrowed_cleanup:
 str x0,[sp,#56]
 ldr x0,[sp,#48]
 cbz x0,wjla_borrowed_return
 ldr x1,[sp,#40]
 mov x8,#215
 svc #0
wjla_borrowed_return:
 ldr x0,[sp,#56]
 WJLA_RESTORE 192
.size trnm_worker_journal_append_log_borrowed_v1,.-trnm_worker_journal_append_log_borrowed_v1
.section .note.GNU-stack,"",%progbits
