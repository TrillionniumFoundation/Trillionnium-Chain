/* Linux AArch64 private Ingress v3 reader.
 * The original HIA stream validator and published callable File bytes are kept.
 * Status UTF8_TAG now transfers the same failed read allocation, protected RO,
 * with its original diagnostic. The actual File is released before publication;
 * that failure skips the final named-file check exactly as the original v3 owner.
 * This source does not provide an ordinary stdin/stdout protocol.
 */
.arch armv8-a
.text
.equ RESULT_MAGIC, 0x3330305741524a57
.equ FILE_MAGIC, 0x31454c49464a5754
.equ MAX_BYTES, 67108864
.equ READ_LIMIT, 67108865
.equ DATA_AT, 4096
.equ RESULT_BYTES, 67117056
.equ MAX_RECORDS, 100000
.equ CHUNK_BYTES, 65536
.equ STDIO_TAG, 0x100000000
.equ SEMANTIC_TAG, 0x300000000
.equ ABI_TAG, 0x400000000
.equ ALLOC_TAG, 0x500000000
.equ UTF8_TAG, 0x600000000
.equ FILE_OPEN, 232
.equ FILE_LOCK, 1112
.equ FILE_CHECK, 1500
.equ FILE_RELEASE, 1844
.equ FILE_METADATA, 2300
.equ FILE_FATAL, 2808
.equ VALIDATOR_ENTRY, 32396
.equ IMAGE_HEADER_BYTES, 232
.equ VALIDATOR_IMAGE_AT, 8192
.equ FILE_IMAGE_AT, 49152
.macro IMM reg,value
 movz \reg, #((\value) & 0xffff)
 movk \reg, #(((\value) >> 16) & 0xffff), lsl #16
 movk \reg, #(((\value) >> 32) & 0xffff), lsl #32
 movk \reg, #(((\value) >> 48) & 0xffff), lsl #48
.endm
.macro SAVE local
 stp x29,x30,[sp,#-16]!
 mov x29,sp
 stp x19,x20,[sp,#-16]!
 stp x21,x22,[sp,#-16]!
 stp x23,x24,[sp,#-16]!
 stp x25,x26,[sp,#-16]!
 stp x27,x28,[sp,#-16]!
 sub sp,sp,#\local
.endm
.macro RESTORE local
 add sp,sp,#\local
 ldp x27,x28,[sp],#16
 ldp x25,x26,[sp],#16
 ldp x23,x24,[sp],#16
 ldp x21,x22,[sp],#16
 ldp x19,x20,[sp],#16
 ldp x29,x30,[sp],#16
 ret
.endm
.macro CHECK_RESULT failure
 cbz x0,\failure
 ldr x9,[x0]
 IMM x10,RESULT_MAGIC
 cmp x9,x10
 b.ne \failure
.endm

/* read_raw(path, length, out_result, utf8_detail).
 * Only the original std::io ENOENT result becomes independent empty data.
 */
.type wjra_read_raw,%function
wjra_read_raw:
 cbz x2,wjra_argument_error
 cbz x3,wjra_argument_error
 SAVE 64
 mov x19,x2
 mov x20,x3
 stp xzr,xzr,[sp]
 mov x2,#0
 mov x3,#0
 mov x4,sp
 bl file_image+FILE_OPEN
 cbz x0,.Lraw_lock
 IMM x9,STDIO_TAG+2
 cmp x0,x9
 b.ne .Lraw_return
 bl wjra_empty_result
 cbnz x0,.Lraw_return
 str x1,[x19]
 b .Lraw_return
.Lraw_lock:
 ldr x0,[sp]
 mov x1,#0
 bl file_image+FILE_LOCK
 cbnz x0,.Lraw_file_cleanup
 ldr x0,[sp]
 bl file_image+FILE_CHECK
 cbnz x0,.Lraw_file_cleanup
 ldr x0,[sp]
 add x1,sp,#8
 mov x2,x20
 bl wjra_read_locked
 cbz x0,.Lraw_after_read
 IMM x9,UTF8_TAG
 cmp x0,x9
 b.ne .Lraw_file_cleanup
 str x0,[sp,#16]
 ldr x0,[sp]
 bl file_image+FILE_RELEASE
 cbnz x0,wjra_abort
 ldr x1,[sp,#8]
 str x1,[x19]
 ldr x0,[sp,#16]
 b .Lraw_return
.Lraw_after_read:
 ldr x0,[sp]
 bl file_image+FILE_CHECK
 cbnz x0,.Lraw_result_cleanup
 ldr x0,[sp]
 bl file_image+FILE_RELEASE
 cbnz x0,wjra_abort
 ldr x1,[sp,#8]
 str x1,[x19]
 mov x0,#0
 b .Lraw_return
.Lraw_result_cleanup:
 str x0,[sp,#16]
 ldr x0,[sp,#8]
 bl wjra_release
 cbnz x0,wjra_abort
 ldr x0,[sp,#16]
.Lraw_file_cleanup:
 str x0,[sp,#16]
 ldr x0,[sp]
 bl file_image+FILE_RELEASE
 cbnz x0,wjra_abort
 ldr x0,[sp,#16]
.Lraw_return:
 RESTORE 64
.size wjra_read_raw,.-wjra_read_raw

/* Metadata cap -> seek0 -> bounded real read -> original HIA stream state.
 * The 32-byte output and 96-byte state are private disjoint stack ranges.
 */
.org 0x400
.type wjra_read_locked,%function
wjra_read_locked:
 cbz x0,wjra_argument_error
 ldr x9,[x0]
 IMM x10,FILE_MAGIC
 cmp x9,x10
 b.ne wjra_argument_error
 ldr x0,[x0,#16]
.Llocked_common:
 cbz x1,wjra_argument_error
 cbz x2,wjra_argument_error
 SAVE 224
 mov x19,x0
 mov x20,x1
 mov x21,x2
 adr x1,.Lempty_path
 mov x2,#0x1000
 mov x3,sp
 bl file_image+FILE_METADATA
 tbnz x0,#63,.Llocked_stdio
 ldr x9,[sp,#48]
 IMM x10,MAX_BYTES
 cmp x9,x10
 b.hi .Llocked_capacity_early
 mov x0,x19
 mov x1,#0
 mov x2,#0
 mov x8,#62
 svc #0
 tbnz x0,#63,.Llocked_stdio
 mov x0,#0
 IMM x1,RESULT_BYTES
 mov x2,#3
 mov x3,#0x22
 mov x4,#-1
 mov x5,#0
 mov x8,#222
 svc #0
 cmn x0,#4095
 b.cs .Llocked_allocation
 mov x22,x0
 IMM x1,RESULT_BYTES
 bl wjra_initialize_result
 ldr x9,[sp,#48]
 str x9,[x22,#56]
 str x19,[x22,#96]
 mov x23,#0
.Llocked_read:
 IMM x9,READ_LIMIT
 cmp x23,x9
 b.hs .Llocked_validate
 sub x2,x9,x23
 IMM x10,CHUNK_BYTES
 cmp x2,x10
 csel x2,x2,x10,ls
 mov x0,x19
 add x1,x22,x23
 add x1,x1,#DATA_AT
 ldr x9,[x22,#40]
 add x9,x9,#1
 str x9,[x22,#40]
 mov x8,#63
 svc #0
 cmn x0,#4
 b.eq .Llocked_read
 tbnz x0,#63,.Llocked_read_error
 cbz x0,.Llocked_validate
 add x23,x23,x0
 str x23,[x22,#48]
 b .Llocked_read
.Llocked_validate:
 mov x9,sp
 mov w10,#8
.Lzero_validator_state:
 stp xzr,xzr,[x9],#16
 subs w10,w10,#1
 b.ne .Lzero_validator_state
 mov x24,#0
.Lvalidator_chunk:
 sub x25,x23,x24
 IMM x9,CHUNK_BYTES
 cmp x25,x9
 csel x25,x25,x9,ls
 add x9,x24,x25
 cmp x9,x23
 cset x10,eq
 str x10,[sp,#32]
 add x0,x22,x24
 add x0,x0,#DATA_AT
 mov x1,x25
 mov x2,sp
 mov x3,#32
 add x4,sp,#32
 mov x5,#96
 bl validator_image+VALIDATOR_ENTRY
 lsr x9,x0,#32
 cbnz x9,wjra_abort
 cbz w0,.Lvalidator_more
 cmp w0,#1
 b.eq .Lvalidator_done
 cmp w0,#2
 b.eq .Llocked_capacity
 cmp w0,#3
 b.eq .Llocked_incomplete
 cmp w0,#4
 b.eq .Lvalidator_utf8
 cmp w0,#5
 b.eq .Llocked_records
 b wjra_abort
.Lvalidator_more:
 add x24,x24,x25
 cmp x24,x23
 b.hs wjra_abort
 b .Lvalidator_chunk
.Lvalidator_utf8:
 ldp x9,x10,[sp,#16]
 stp x9,x10,[x22,#112]
 str x23,[x22,#24]
 mov x9,#1
 str x9,[x22,#72]
 IMM x9,UTF8_TAG
 str x9,[x22,#104]
 mov x0,x22
 ldr x1,[x22,#8]
 mov x2,#1
 mov x8,#226
 svc #0
 tbnz x0,#63,.Llocked_protection
 ldp x9,x10,[x22,#112]
 stp x9,x10,[x21]
 str x22,[x20]
 IMM x0,UTF8_TAG
 b .Llocked_return
.Lvalidator_done:
 add x24,x24,x25
 cmp x24,x23
 b.ne wjra_abort
 ldr x9,[sp]
 cmp x9,x23
 b.ne wjra_abort
 ldr x9,[sp,#8]
 str x9,[x22,#32]
 str x23,[x22,#24]
 mov x9,#1
 str x9,[x22,#72]
 mov x0,x22
 ldr x1,[x22,#8]
 mov x2,#1
 mov x8,#226
 svc #0
 tbnz x0,#63,.Llocked_protection
 str x22,[x20]
 mov x0,#0
 b .Llocked_return
.Llocked_capacity_early:
 IMM x0,SEMANTIC_TAG+8
 b .Llocked_return
.Llocked_capacity:
 IMM x0,SEMANTIC_TAG+8
 b .Llocked_cleanup
.Llocked_incomplete:
 IMM x0,SEMANTIC_TAG+9
 b .Llocked_cleanup
.Llocked_records:
 IMM x0,SEMANTIC_TAG+10
 b .Llocked_cleanup
.Llocked_read_error:
 bl wjra_stdio_error
 b .Llocked_cleanup
.Llocked_protection:
 bl wjra_allocation_error
.Llocked_cleanup:
 str x0,[sp,#144]
 mov x0,x22
 ldr x1,[x22,#8]
 mov x8,#215
 svc #0
 cbnz x0,wjra_abort
 ldr x0,[sp,#144]
 b .Llocked_return
.Llocked_stdio:
 bl wjra_stdio_error
 b .Llocked_return
.Llocked_allocation:
 bl wjra_allocation_error
.Llocked_return:
 RESTORE 224
.size wjra_read_locked,.-wjra_read_locked

/* Newly mapped pages are zero; only the original defined fields are set. */
.type wjra_initialize_result,%function
wjra_initialize_result:
 IMM x9,RESULT_MAGIC
 stp x9,x1,[x0]
 mov x9,#DATA_AT
 str x9,[x0,#16]
 IMM x9,MAX_BYTES
 str x9,[x0,#80]
 IMM x9,MAX_RECORDS
 str x9,[x0,#88]
 mov x9,#-1
 str x9,[x0,#96]
 ret
.size wjra_initialize_result,.-wjra_initialize_result

.type wjra_empty_result,%function
wjra_empty_result:
 SAVE 16
 mov x0,#0
 mov x1,#8192
 mov x2,#3
 mov x3,#0x22
 mov x4,#-1
 mov x5,#0
 mov x8,#222
 svc #0
 cmn x0,#4095
 b.cs .Lempty_allocation
 mov x19,x0
 mov x1,#8192
 bl wjra_initialize_result
 mov x9,#1
 stp x9,x9,[x19,#64]
 mov x0,x19
 mov x1,#8192
 mov x2,#1
 mov x8,#226
 svc #0
 tbnz x0,#63,.Lempty_protection
 mov x1,x19
 mov x0,#0
 b .Lempty_return
.Lempty_protection:
 bl wjra_allocation_error
 str x0,[sp]
 mov x0,x19
 mov x1,#8192
 mov x8,#215
 svc #0
 cbnz x0,wjra_abort
 ldr x0,[sp]
 b .Lempty_return
.Lempty_allocation:
 bl wjra_allocation_error
.Lempty_return:
 RESTORE 16
.size wjra_empty_result,.-wjra_empty_result

/* Borrow the full original nonnegative signed Unix FD domain. */
.org 0x900
.type wjra_read_fd,%function
wjra_read_fd:
 tbnz x0,#63,wjra_argument_error
 mov w9,#0x7fffffff
 cmp x0,x9
 b.hi wjra_argument_error
 b .Llocked_common
.size wjra_read_fd,.-wjra_read_fd

.org 0xa00
.type wjra_snapshot,%function
wjra_snapshot:
 CHECK_RESULT wjra_argument_error
 cbz x1,wjra_argument_error
 mov x9,#8
.Lsnapshot_copy:
 ldp x10,x11,[x0],#16
 stp x10,x11,[x1],#16
 subs x9,x9,#1
 b.ne .Lsnapshot_copy
 mov x0,#0
 ret
.size wjra_snapshot,.-wjra_snapshot

.org 0xb00
.type wjra_view,%function
wjra_view:
 CHECK_RESULT wjra_argument_error
 cbz x1,wjra_argument_error
 cbz x2,wjra_argument_error
 add x9,x0,#DATA_AT
 str x9,[x1]
 ldr x9,[x0,#24]
 str x9,[x2]
 mov x0,#0
 ret
.size wjra_view,.-wjra_view

/* copy_chunk(owner, offset, destination, capacity, out_written).
 * Keep every output byte unchanged on private-ABI refusal.
 */
.org 0xc00
.type wjra_copy_chunk,%function
wjra_copy_chunk:
 CHECK_RESULT wjra_argument_error
 cbz x4,wjra_argument_error
 tbnz x3,#63,wjra_argument_error
 cbz x3,.Lchunk_span_valid
 cbz x2,wjra_argument_error
 adds x9,x2,x3
 b.cs wjra_argument_error
.Lchunk_span_valid:
 ldr x9,[x0,#24]
 cmp x1,x9
 b.hi wjra_argument_error
 sub x9,x9,x1
 cmp x3,x9
 csel x10,x3,x9,ls
 add x11,x0,x1
 add x11,x11,#DATA_AT
 mov x12,#0
 cbz x10,.Lchunk_complete
.Lchunk_copy:
 ldrb w13,[x11,x12]
 strb w13,[x2,x12]
 add x12,x12,#1
 cmp x12,x10
 b.lo .Lchunk_copy
.Lchunk_complete:
 str x10,[x4]
 mov x0,#0
 ret
.size wjra_copy_chunk,.-wjra_copy_chunk

.org 0xd00
.type wjra_release,%function
wjra_release:
 CHECK_RESULT wjra_argument_error
 ldr x1,[x0,#8]
 mov x8,#215
 svc #0
 tbnz x0,#63,wjra_stdio_error
 mov x0,#0
 ret
.size wjra_release,.-wjra_release
.type wjra_argument_error,%function
wjra_argument_error:
 IMM x0,ABI_TAG
 ret
.size wjra_argument_error,.-wjra_argument_error
.type wjra_stdio_error,%function
wjra_stdio_error:
 neg x0,x0
 IMM x9,STDIO_TAG
 orr x0,x0,x9
 ret
.size wjra_stdio_error,.-wjra_stdio_error
.type wjra_allocation_error,%function
wjra_allocation_error:
 neg x0,x0
 IMM x9,ALLOC_TAG
 orr x0,x0,x9
 ret
.size wjra_allocation_error,.-wjra_allocation_error
.type wjra_abort,%function
wjra_abort:
 b file_image+FILE_FATAL
.size wjra_abort,.-wjra_abort
.Lempty_path:
 .byte 0
.balign 4

/* The authoring control fills only the exact linked original HIA text.
 * Remaining space is zero. The published File image follows this body.
 */
.org VALIDATOR_IMAGE_AT-IMAGE_HEADER_BYTES
validator_image:
.org FILE_IMAGE_AT-IMAGE_HEADER_BYTES
file_image:
.section .note.GNU-stack,"",%progbits
