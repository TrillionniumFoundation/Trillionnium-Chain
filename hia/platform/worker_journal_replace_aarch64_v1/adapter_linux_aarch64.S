/* Candidate Linux AArch64 replace<MessageIngressRecord> owner.
 * Port of the fixed x64 composition at c8fea38ea26d16dbd578c8ed62361b92d5578b5d.
 * HIA still owns typed encoding and digest comparison; no host serializer.
 * This source has NOT been assembled, linked, executed or semantically qualified.
 * Link only with the exact dependency images and layout-required.ld assertions. */
.arch armv8-a
.text
.equ WJR_STDIO,0x100000000
.equ WJR_SEMANTIC,0x300000000
.equ WJR_ABI,0x400000000
.equ WJR_ALLOCATION,0x500000000
.equ WJR_INTERNAL,0x800000000
.equ WJR_MAGIC,0x00314c50524a5754
.equ WJR_OWNER_LOCAL,1552
.equ WJR_NORMAL_LOCAL,8480
.equ WJR_STDIO_AT_FILE,12288

.macro WJR_IMM reg,value
 movz \reg,#((\value)&0xffff)
 movk \reg,#(((\value)>>16)&0xffff),lsl #16
 movk \reg,#(((\value)>>32)&0xffff),lsl #32
 movk \reg,#(((\value)>>48)&0xffff),lsl #48
.endm
.macro WJR_SAVE local
 .if ((\local)&15)
  .error "WJR local frame must preserve 16-byte SP alignment"
 .endif
 stp x29,x30,[sp,#-16]!
 mov x29,sp
 stp x19,x20,[sp,#-16]!
 stp x21,x22,[sp,#-16]!
 stp x23,x24,[sp,#-16]!
 stp x25,x26,[sp,#-16]!
 stp x27,x28,[sp,#-16]!
 mov x16,#\local
 sub sp,sp,x16
.endm
.macro WJR_RESTORE local
 mov x16,#\local
 add sp,sp,x16
 ldp x27,x28,[sp],#16
 ldp x25,x26,[sp],#16
 ldp x23,x24,[sp],#16
 ldp x21,x22,[sp],#16
 ldp x19,x20,[sp],#16
 ldp x29,x30,[sp],#16
 ret
.endm
.macro WJR_ADDRESS reg,label
 adrp \reg,\label
 add \reg,\reg,:lo12:\label
.endm

/* Six borrowed arguments x0..x5. Expected is 32 live bytes; result is 80
 * writable bytes. All caller spans are disjoint, as in the original header.
 *
 * Local bytes:
 *   0..47 inputs; 48 lock; 56 reader; 64 encoded map; 72 encoded length;
 *   80 view data; 88 view length; 96 primary result; 104/112 UTF-8 diagnostic;
 *   128..255 encode scratch (128);
 *   256..319 expected/current digest I/O (64);
 *   320..1527 digest scratch (1208). Local frame rounds up to 1552.
 */
.globl trnm_worker_journal_replace_v1
.type trnm_worker_journal_replace_v1,%function
trnm_worker_journal_replace_v1:
 cbz x4,.Lwjr_bad_abi
 cbz x5,.Lwjr_bad_abi
 tbnz x1,#63,.Lwjr_bad_abi
 tbnz x3,#63,.Lwjr_bad_abi
 cbnz x0,.Lwjr_path_ok
 cbnz x1,.Lwjr_bad_abi
.Lwjr_path_ok:
 cbnz x2,.Lwjr_wire_ok
 cbnz x3,.Lwjr_bad_abi
.Lwjr_wire_ok:
 WJR_SAVE WJR_OWNER_LOCAL
 stp x0,x1,[sp]
 stp x2,x3,[sp,#16]
 stp x4,x5,[sp,#32]
 stp xzr,xzr,[sp,#48]
 stp xzr,xzr,[sp,#64]
 stp xzr,xzr,[x5]
 stp xzr,xzr,[x5,#16]
 stp xzr,xzr,[x5,#32]
 stp xzr,xzr,[x5,#48]
 stp xzr,xzr,[x5,#64]
 WJR_IMM x9,WJR_MAGIC
 str x9,[x5]
 mov x9,#1
 str x9,[x5,#40]

 /* Complete measurement/refusal precedes allocation and filesystem effects. */
 ldp x0,x1,[sp,#16]
 add x2,sp,#256
 mov x3,#0
 add x4,sp,#128
 mov x5,#128
 bl wjr_encode
 cbz x0,.Lwjr_encoded
 mov w9,#0xfffffffe
 cmp x0,x9
 b.ne .Lwjr_encode_error
 ldr x1,[sp,#136]
 cbz x1,.Lwjr_internal_error
 mov x9,#67108864
 cmp x1,x9
 b.hi .Lwjr_internal_error
 str x1,[sp,#72]
 mov x0,#0
 mov x2,#3
 mov x3,#0x22
 mov x4,#-1
 mov x5,#0
 mov x8,#222
 svc #0
 cmn x0,#4095
 b.cs .Lwjr_allocation_errno
 str x0,[sp,#64]
 mov x2,x0
 ldp x0,x1,[sp,#16]
 ldr x3,[sp,#72]
 add x4,sp,#128
 mov x5,#128
 bl wjr_encode
 ldr x9,[sp,#72]
 cmp x0,x9
 b.ne .Lwjr_internal_error

.Lwjr_encoded:
 ldr x9,[sp,#40]
 ldr x10,[sp,#72]
 str x10,[x9,#8]
 mov x10,#2
 str x10,[x9,#40]
 ldp x0,x1,[sp]
 add x2,sp,#48
 bl wjr_snapshot_lock
 cbnz x0,.Lwjr_finish

 ldr x9,[sp,#40]
 mov x10,#3
 str x10,[x9,#40]
 ldp x0,x1,[sp]
 add x2,sp,#56
 add x3,sp,#104
 bl wjr_read_raw
 cbz x0,.Lwjr_view
 WJR_IMM x9,0x600000000
 cmp x0,x9
 b.ne .Lwjr_finish
 ldr x9,[sp,#40]
 ldp x10,x11,[sp,#104]
 stp x10,x11,[x9,#24]
 b .Lwjr_finish

.Lwjr_view:
 ldr x0,[sp,#56]
 add x1,sp,#80
 add x2,sp,#88
 bl wjr_read_view
 cbnz x0,.Lwjr_finish
 ldr x9,[sp,#40]
 ldr x10,[sp,#88]
 str x10,[x9,#16]
 mov x10,#4
 str x10,[x9,#40]

 ldr x9,[sp,#32]
 ldp x10,x11,[x9]
 stp x10,x11,[sp,#256]
 ldp x10,x11,[x9,#16]
 stp x10,x11,[sp,#272]
 ldp x0,x1,[sp,#80]
 add x2,sp,#256
 mov x3,#64
 add x4,sp,#320
 mov x5,#1208
 bl wjr_digest
 mov x19,x0
 ldr x9,[sp,#40]
 ldp x10,x11,[sp,#288]
 stp x10,x11,[x9,#48]
 ldp x10,x11,[sp,#304]
 stp x10,x11,[x9,#64]
 cmp x19,#1
 b.eq .Lwjr_stale
 cbnz x19,.Lwjr_internal_error

 mov x10,#5
 str x10,[x9,#40]
 ldp x0,x1,[sp]
 ldp x2,x3,[sp,#64]
 bl trnm_worker_journal_atomic_write_v1
 cbnz x0,.Lwjr_finish
 ldr x9,[sp,#40]
 mov x10,#6
 str x10,[x9,#40]
 b .Lwjr_finish

.Lwjr_stale:
 WJR_IMM x0,WJR_SEMANTIC+15
 b .Lwjr_finish
.Lwjr_encode_error:
 mov w9,#0xfffffffd
 cmp x0,x9
 b.eq .Lwjr_record_capacity
 mov w9,#0xfffffffc
 cmp x0,x9
 b.eq .Lwjr_byte_capacity
 mov w9,#0xffffffff
 cmp x0,x9
 b.ne .Lwjr_internal_error
 WJR_IMM x0,WJR_ABI+1
 b .Lwjr_finish
.Lwjr_record_capacity:
 WJR_IMM x0,WJR_SEMANTIC+10
 b .Lwjr_finish
.Lwjr_byte_capacity:
 WJR_IMM x0,WJR_SEMANTIC+8
 b .Lwjr_finish
.Lwjr_allocation_errno:
 neg x0,x0
 WJR_IMM x9,WJR_ALLOCATION
 orr x0,x0,x9
 b .Lwjr_finish
.Lwjr_internal_error:
 WJR_IMM x0,WJR_INTERNAL+65539
.Lwjr_finish:
 str x0,[sp,#96]
 /* Original drops preserve the primary Result, including ignored munmap rc. */
 ldr x0,[sp,#56]
 cbz x0,.Lwjr_drop_lock
 bl wjr_read_release
.Lwjr_drop_lock:
 ldr x0,[sp,#48]
 cbz x0,.Lwjr_drop_encoded
 bl wjr_snapshot_release
.Lwjr_drop_encoded:
 ldr x0,[sp,#64]
 cbz x0,.Lwjr_return
 ldr x1,[sp,#72]
 mov x8,#215
 svc #0
.Lwjr_return:
 ldr x0,[sp,#96]
 WJR_RESTORE WJR_OWNER_LOCAL
.size trnm_worker_journal_replace_v1,.-trnm_worker_journal_replace_v1
.Lwjr_bad_abi:
 WJR_IMM x0,WJR_ABI
 ret

/* Tail veneers use only AAPCS64 scratch registers x16/x17. In particular,
 * no cross-object reference to the Writer's local stdio symbol is emitted.
 * The linker must enforce stdio RX = global wjw_file_image + 12288. */
.macro WJR_IMAGE_ENTRY name,base,offset
 .type \name,%function
\name:
 WJR_ADDRESS x16,\base
 mov x17,#\offset
 add x16,x16,x17
 br x16
 .size \name,.-\name
.endm
WJR_IMAGE_ENTRY wjr_snapshot_lock,wjr_lock_image,1000
WJR_IMAGE_ENTRY wjr_snapshot_release,wjr_lock_image,2664
WJR_IMAGE_ENTRY wjr_read_raw,wjr_reader_image,232
WJR_IMAGE_ENTRY wjr_read_view,wjr_reader_image,3048
WJR_IMAGE_ENTRY wjr_read_release,wjr_reader_image,3560
WJR_IMAGE_ENTRY wjr_file_init,wjw_file_image,WJR_STDIO_AT_FILE+5292
WJR_IMAGE_ENTRY wjr_file_stdin,wjw_file_image,WJR_STDIO_AT_FILE+4892
WJR_IMAGE_ENTRY wjr_file_stdout,wjw_file_image,WJR_STDIO_AT_FILE+5072

.include "normal_linux_aarch64.inc"

/* Exact head of the qualified 20480-byte Lock image. Its File tail is the
 * unmodified Writer's File RX/RW, placed immediately after these 8192 bytes. */
.section .wjl_rx,"ax",%progbits
.balign 4096
.globl wjr_lock_image
.hidden wjr_lock_image
wjr_lock_image:
 .incbin "lock-image.head"
 .if (.-wjr_lock_image) != 8192
  .error "Lock head must be exactly 8192 bytes"
 .endif

/* Preserve the entire qualified Reader: 57344 RX bytes plus 4096 RW bytes. */
.section .wjr_read_rx,"ax",%progbits
.balign 4096
.globl wjr_reader_image
.hidden wjr_reader_image
wjr_reader_image:
 .incbin "reader-image.rx"
 .if (.-wjr_reader_image) != 57344
  .error "Reader RX must be exactly 57344 bytes"
 .endif
.section .wjr_read_rw,"aw",%progbits
.balign 4096
.globl wjr_reader_state
.hidden wjr_reader_state
wjr_reader_state:
 .incbin "reader-image.rw"
 .if (.-wjr_reader_state) != 4096
  .error "Reader RW must be exactly 4096 bytes"
 .endif
.section .note.GNU-stack,"",%progbits
