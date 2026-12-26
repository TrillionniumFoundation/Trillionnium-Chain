/* Reviewed Linux AArch64 allocation and call boundary.
 * Original HIA owns clock conversion, Ack JSON and journal admission. */
.text
.macro WJAA_CONST reg,value
 movz \reg,#((\value)&0xffff)
 movk \reg,#(((\value)>>16)&0xffff),lsl #16
 movk \reg,#(((\value)>>32)&0xffff),lsl #32
 movk \reg,#(((\value)>>48)&0xffff),lsl #48
.endm
.macro WJAA_SAVE
 sub sp,sp,#416
 stp x19,x20,[sp,#320]
 stp x21,x22,[sp,#336]
 stp x23,x24,[sp,#352]
 stp x25,x26,[sp,#368]
 stp x27,x28,[sp,#384]
 stp x29,x30,[sp,#400]
.endm
.macro WJAA_RESTORE
 ldp x19,x20,[sp,#320]
 ldp x21,x22,[sp,#336]
 ldp x23,x24,[sp,#352]
 ldp x25,x26,[sp,#368]
 ldp x27,x28,[sp,#384]
 ldp x29,x30,[sp,#400]
 add sp,sp,#416
 ret
.endm
.set LOG_APPEND_MAGIC,0x0031304f41414a57
.set LOG_JSON_MAGIC,0x31304a4b43414a57
.globl trnm_worker_journal_append_ack_v1
.type trnm_worker_journal_append_ack_v1,%function
trnm_worker_journal_append_ack_v1:
 cbz x4,wjaa_initial_abi
 tbnz x1,#63,wjaa_initial_abi
 tbnz x3,#63,wjaa_initial_abi
 cbnz x0,wjaa_path_ok
 cbnz x1,wjaa_initial_abi
wjaa_path_ok:
 cbnz x2,wjaa_record_ok
 cbnz x3,wjaa_initial_abi
wjaa_record_ok:
 WJAA_SAVE
 stp x0,x1,[sp]
 stp x2,x3,[sp,#16]
 str x4,[sp,#32]
 stp xzr,xzr,[sp,#48]
 str xzr,[sp,#72]
 mov x9,x4
 mov x10,#10
wjaa_clear_output:
 stp xzr,xzr,[x9],#16
 subs x10,x10,#1
 b.ne wjaa_clear_output
 WJAA_CONST x9,LOG_APPEND_MAGIC
 str x9,[x4]
 ldr x9,[sp,#24]
 cmp x9,#256
 b.lo wjaa_bad_record
 mov x9,#1
 str x9,[x4,#8]
 add x0,x4,#32
 bl trnm_worker_now_ms_v1
 cbnz x0,wjaa_cleanup
 ldr x4,[sp,#32]
 mov x9,#2
 str x9,[x4,#8]
 /* Checked virtual capacity follows the clock; original HIA admits, measures
  * and emits every byte of the record exactly once. */
 ldr x9,[sp,#24]
 mov x10,#6
 umulh x11,x9,x10
 cbnz x11,wjaa_allocation_capacity
 mul x9,x9,x10
 tbnz x9,#63,wjaa_allocation_capacity
 adds x9,x9,#1024
 b.vs wjaa_allocation_capacity
 str x9,[sp,#56]
 mov x0,#0
 ldr x1,[sp,#24]
 mov x2,#3
 mov x3,#0x22
 mov x4,#-1
 mov x5,#0
 mov x8,#222
 svc #0
 cmn x0,#4095
 b.cs wjaa_allocation_errno
 str x0,[sp,#72]
 ldp x9,x10,[sp,#16]
 mov x11,#0
wjaa_copy_record:
 cmp x11,x10
 b.hs wjaa_record_copied
 ldrb w12,[x9,x11]
 strb w12,[x0,x11]
 add x11,x11,#1
 b wjaa_copy_record
wjaa_record_copied:
 ldr x4,[sp,#32]
 ldp x9,x10,[x4,#72]
 stp x9,x10,[x0,#96]
wjaa_allocate_output:
 mov x0,#0
 ldr x1,[sp,#56]
 mov x2,#3
 mov x3,#0x22
 mov x4,#-1
 mov x5,#0
 mov x8,#222
 svc #0
 cmn x0,#4095
 b.cs wjaa_allocation_errno
 str x0,[sp,#48]
 mov x2,x0
 ldr x0,[sp,#72]
 ldr x1,[sp,#24]
 ldr x3,[sp,#56]
 add x4,sp,#96
 mov x5,#128
 bl wjaa_encode_hia
 cbnz x0,wjaa_encode_error
 ldr x2,[sp,#48]
 WJAA_CONST x9,LOG_JSON_MAGIC
 ldr x10,[x2]
 cmp x10,x9
 b.ne wjaa_invariant
 ldr x9,[sp,#56]
 sub x9,x9,#16
 ldr x3,[x2,#8]
 cmp x3,x9
 b.hi wjaa_invariant
 ldr x4,[sp,#32]
 str x3,[x4,#16]
 mov x9,#3
 str x9,[x4,#8]
 /* Complete encoded JSON precedes every append file or directory effect. */
 ldp x0,x1,[sp]
 add x2,x2,#16
 add x4,x4,#96
 bl trnm_worker_journal_append_v1
 b wjaa_cleanup

wjaa_bad_record:
 mov x0,#102
wjaa_encode_error:
 ldr x9,[sp,#32]
 str x0,[x9,#24]
 lsr x10,x0,#32
 cbnz x10,wjaa_invariant
 cmp w0,#102
 b.eq wjaa_encode_status
 cmp w0,#103
 b.ne wjaa_invariant
wjaa_encode_status:
 WJAA_CONST x9,0xa00000000
 orr x0,x0,x9
 b wjaa_cleanup
wjaa_invariant:
 WJAA_CONST x0,0x400000002
 b wjaa_cleanup
wjaa_allocation_capacity:
 WJAA_CONST x0,0x50000000c
 b wjaa_cleanup
wjaa_allocation_errno:
 neg x0,x0
 WJAA_CONST x9,0x500000000
 orr x0,x0,x9
wjaa_cleanup:
 str x0,[sp,#64]
 ldr x0,[sp,#48]
 cbz x0,wjaa_drop_record
 ldr x1,[sp,#56]
 mov x8,#215
 svc #0
wjaa_drop_record:
 ldr x0,[sp,#72]
 cbz x0,wjaa_return
 ldr x1,[sp,#24]
 mov x8,#215
 svc #0
wjaa_return:
 ldr x0,[sp,#64]
 WJAA_RESTORE
wjaa_initial_abi:
 WJAA_CONST x0,0x400000001
 ret
.size trnm_worker_journal_append_ack_v1,.-trnm_worker_journal_append_ack_v1

/* Borrowed fields preserve clock-before-allocation order. Frame/alias
 * validation has no observable effect and never accesses empty field spans. */
.globl trnm_worker_journal_append_ack_borrowed_v1
.type trnm_worker_journal_append_ack_borrowed_v1,%function
trnm_worker_journal_append_ack_borrowed_v1:
 cbz x4,wjaa_initial_abi
 cmp x3,#144
 b.ne wjaa_initial_abi
 cbz x2,wjaa_initial_abi
 tbnz x1,#63,wjaa_initial_abi
 cbnz x0,wjaa_borrowed_path_ok
 cbnz x1,wjaa_initial_abi
wjaa_borrowed_path_ok:
 WJAA_SAVE
 stp x0,x1,[sp]
 stp x2,x3,[sp,#16]
 str x4,[sp,#32]
 stp xzr,xzr,[sp,#48]
 str xzr,[sp,#72]
 adds x19,x4,#160
 b.cs wjaa_borrowed_bad_frame
 adds x9,x2,#144
 b.cs wjaa_borrowed_bad_frame
 cmp x2,x19
 b.hs wjaa_borrowed_frame_disjoint
 cmp x4,x9
 b.lo wjaa_borrowed_bad_frame
wjaa_borrowed_frame_disjoint:
 cbz x1,wjaa_borrowed_path_disjoint
 adds x9,x0,x1
 b.cs wjaa_borrowed_bad_frame
 cmp x0,x19
 b.hs wjaa_borrowed_path_disjoint
 cmp x4,x9
 b.lo wjaa_borrowed_bad_frame
wjaa_borrowed_path_disjoint:
 WJAA_CONST x9,0x0031304246414a57
 ldr x10,[x2]
 cmp x10,x9
 b.ne wjaa_borrowed_bad_frame
 ldr x9,[x2,#8]
 cmp x9,#144
 b.ne wjaa_borrowed_bad_frame
 ldr x9,[x2,#24]
 cmp x9,#1
 b.ne wjaa_borrowed_bad_frame
 add x20,x2,#24
 mov x21,#5
wjaa_borrowed_validate_field:
 ldr x9,[x20]
 cmp x9,#1
 b.hi wjaa_borrowed_bad_frame
 cbnz x9,wjaa_borrowed_present_field
 ldp x9,x10,[x20,#8]
 orr x9,x9,x10
 cbnz x9,wjaa_borrowed_bad_frame
 b wjaa_borrowed_next_field
wjaa_borrowed_present_field:
 ldr x10,[x20,#16]
 tbnz x10,#63,wjaa_borrowed_bad_frame
 cbz x10,wjaa_borrowed_next_field
 ldr x11,[x20,#8]
 cbz x11,wjaa_borrowed_bad_frame
 adds x9,x11,x10
 b.cs wjaa_borrowed_bad_frame
 cmp x11,x19
 b.hs wjaa_borrowed_next_field
 cmp x4,x9
 b.lo wjaa_borrowed_bad_frame
wjaa_borrowed_next_field:
 add x20,x20,#24
 subs x21,x21,#1
 b.ne wjaa_borrowed_validate_field
 mov x9,x4
 mov x10,#10
wjaa_borrowed_clear_output:
 stp xzr,xzr,[x9],#16
 subs x10,x10,#1
 b.ne wjaa_borrowed_clear_output
 WJAA_CONST x9,LOG_APPEND_MAGIC
 str x9,[x4]
 mov x9,#1
 str x9,[x4,#8]
 add x0,x4,#32
 bl trnm_worker_now_ms_v1
 cbnz x0,wjaa_cleanup
 ldr x4,[sp,#32]
 mov x9,#2
 str x9,[x4,#8]
 /* All length sums and both virtual allocations occur after the clock. */
 ldr x2,[sp,#16]
 add x20,x2,#24
 mov x21,#5
 mov x9,#256
wjaa_borrowed_sum:
 ldr x10,[x20,#16]
 adds x9,x9,x10
 b.vs wjaa_allocation_capacity
 add x20,x20,#24
 subs x21,x21,#1
 b.ne wjaa_borrowed_sum
 str x9,[sp,#24]
 mov x10,#6
 umulh x11,x9,x10
 cbnz x11,wjaa_allocation_capacity
 mul x9,x9,x10
 tbnz x9,#63,wjaa_allocation_capacity
 adds x9,x9,#1024
 b.vs wjaa_allocation_capacity
 str x9,[sp,#56]
 mov x0,#0
 ldr x1,[sp,#24]
 mov x2,#3
 mov x3,#0x22
 mov x4,#-1
 mov x5,#0
 mov x8,#222
 svc #0
 cmn x0,#4095
 b.cs wjaa_allocation_errno
 str x0,[sp,#72]
 mov x9,x0
 mov x10,#16
wjaa_borrowed_zero_header:
 stp xzr,xzr,[x9],#16
 subs x10,x10,#1
 b.ne wjaa_borrowed_zero_header
 mov x2,x0
 WJAA_CONST x9,0x3130524b43414a57
 str x9,[x2]
 ldr x9,[sp,#24]
 str x9,[x2,#8]
 mov x9,#-1
 str x9,[x2,#80]
 ldr x4,[sp,#32]
 ldp x9,x10,[x4,#72]
 stp x9,x10,[x2,#96]
 ldr x9,[sp,#16]
 ldr x10,[x9,#16]
 str x10,[x2,#112]
 add x20,x9,#24
 add x21,x2,#128
 add x22,x2,#256
 mov x23,#0
 mov x24,#1
 mov x25,#5
wjaa_borrowed_copy_field:
 ldr x9,[x20]
 cbz x9,wjaa_borrowed_copy_next
 str x23,[x21]
 ldr x10,[x20,#16]
 str x10,[x21,#8]
 ldr x9,[x2,#120]
 orr x9,x9,x24
 str x9,[x2,#120]
 add x23,x23,x10
 ldr x9,[x20,#8]
 mov x11,#0
wjaa_borrowed_copy_bytes:
 cmp x11,x10
 b.hs wjaa_borrowed_field_copied
 ldrb w12,[x9,x11]
 strb w12,[x22,x11]
 add x11,x11,#1
 b wjaa_borrowed_copy_bytes
wjaa_borrowed_field_copied:
 add x22,x22,x10
wjaa_borrowed_copy_next:
 add x20,x20,#24
 add x21,x21,#16
 lsl x24,x24,#1
 subs x25,x25,#1
 b.ne wjaa_borrowed_copy_field
 str x23,[x2,#208]
 b wjaa_allocate_output
wjaa_borrowed_bad_frame:
 WJAA_CONST x0,0x400000001
 str x0,[sp,#64]
 b wjaa_return
.size trnm_worker_journal_append_ack_borrowed_v1,.-trnm_worker_journal_append_ack_borrowed_v1
.section .note.GNU-stack,"",@progbits
