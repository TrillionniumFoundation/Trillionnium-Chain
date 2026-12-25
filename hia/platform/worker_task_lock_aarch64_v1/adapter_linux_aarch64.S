/* Linux AArch64 platform ownership. task_lock_path remains genuine HIA.
 * The exact qualified JournalLock/File image owns directory and file effects.
 * TaskExecutionLock adds the original one explicit Unlock before File::drop.
 */
.arch armv8-a
.text
.set ABITAG,0x400000000
.set ALLOCTAG,0x500000000
.set INTERNALTAG,0x600000000
.set FILEMAGIC,0x31454c49464a5754
.include "lock_offsets.inc"
.macro WTL_CONST reg,value
 movz \reg,#((\value)&0xffff)
 movk \reg,#(((\value)>>16)&0xffff),lsl #16
 movk \reg,#(((\value)>>32)&0xffff),lsl #32
 movk \reg,#(((\value)>>48)&0xffff),lsl #48
.endm
.macro WTL_SAVE size
 sub sp,sp,#(96+\size)
 stp x19,x20,[sp,#(\size+0)]
 stp x21,x22,[sp,#(\size+16)]
 stp x23,x24,[sp,#(\size+32)]
 stp x25,x26,[sp,#(\size+48)]
 stp x27,x28,[sp,#(\size+64)]
 stp x29,x30,[sp,#(\size+80)]
.endm
.macro WTL_RESTORE size
 ldp x19,x20,[sp,#(\size+0)]
 ldp x21,x22,[sp,#(\size+16)]
 ldp x23,x24,[sp,#(\size+32)]
 ldp x25,x26,[sp,#(\size+48)]
 ldp x27,x28,[sp,#(\size+64)]
 ldp x29,x30,[sp,#(\size+80)]
 add sp,sp,#(96+\size)
 ret
.endm
.hidden wtl_path_hia
.balign 4
.global trnm_worker_task_lock_acquire_v1
.type trnm_worker_task_lock_acquire_v1,%function
trnm_worker_task_lock_acquire_v1:
 cbz x3,wtl_argument_error
 cbz x4,wtl_argument_error
 WTL_CONST x9,0x7fffffffffffff7f
 cmp x1,x9
 b.hi wtl_argument_error
 cbz x1,wtl_valid
 cbz x0,wtl_argument_error
wtl_valid:
 WTL_SAVE 96
 stp x0,x1,[sp]
 str x2,[sp,#16]
 str x3,[sp,#24]
 str x4,[sp,#32]
 str xzr,[sp,#40]
 str xzr,[sp,#48]
 add x9,x1,#24
 str x9,[sp,#64]
 add x10,x1,#96
 str x10,[sp,#72]
 mov x1,x9
 bl wtl_map
 cmn x0,#4095
 b.cs wtl_allocate_error
 str x0,[sp,#40]
 WTL_CONST x9,0x31485441504c5457
 str x9,[x0]
 ldr x9,[sp,#16]
 str x9,[x0,#8]
 ldr x11,[sp,#8]
 str x11,[x0,#16]
 add x12,x0,#24
 ldr x10,[sp]
 mov x9,#0
wtl_copy_request:
 cmp x9,x11
 b.hs wtl_request_copied
 ldrb w13,[x10,x9]
 strb w13,[x12,x9]
 add x9,x9,#1
 b wtl_copy_request
wtl_request_copied:
 ldr x1,[sp,#72]
 bl wtl_map
 cmn x0,#4095
 b.cs wtl_allocate_error
 str x0,[sp,#48]
 mov x2,x0
 ldr x0,[sp,#40]
 ldr x1,[sp,#64]
 ldr x3,[sp,#72]
 add x4,sp,#80
 mov x5,#0
 bl wtl_path_hia
 cbnz w0,wtl_internal_error
 ldr x0,[sp,#48]
 ldr x9,[x0]
 WTL_CONST x10,0x3130304f504c5457
 cmp x9,x10
 b.ne wtl_internal_error
 ldr x1,[x0,#8]
 ldr x9,[sp,#72]
 sub x9,x9,#16
 cmp x1,x9
 b.hi wtl_internal_error
 add x0,x0,#16
 ldr x2,[sp,#24]
 ldr x3,[sp,#32]
 bl wtl_try_lock_path
 b wtl_cleanup
wtl_internal_error:
 WTL_CONST x0,INTERNALTAG
 b wtl_cleanup
wtl_allocate_error:
 neg x0,x0
 WTL_CONST x9,ALLOCTAG
 orr x0,x0,x9
wtl_cleanup:
 str x0,[sp,#56]
 ldr x0,[sp,#48]
 cbz x0,wtl_cleanup_request
 ldr x1,[sp,#72]
 mov x8,#215
 svc #0
wtl_cleanup_request:
 ldr x0,[sp,#40]
 cbz x0,wtl_return
 ldr x1,[sp,#64]
 mov x8,#215
 svc #0
wtl_return:
 ldr x0,[sp,#56]
 WTL_RESTORE 96
.size trnm_worker_task_lock_acquire_v1,.-trnm_worker_task_lock_acquire_v1

.global trnm_worker_task_lock_snapshot_v1
.type trnm_worker_task_lock_snapshot_v1,%function
trnm_worker_task_lock_snapshot_v1:
 b wtl_snapshot
.size trnm_worker_task_lock_snapshot_v1,.-trnm_worker_task_lock_snapshot_v1

.global trnm_worker_task_lock_release_v1
.type trnm_worker_task_lock_release_v1,%function
trnm_worker_task_lock_release_v1:
 cbz x0,wtl_argument_error
 ldr x9,[x0]
 WTL_CONST x10,FILEMAGIC
 cmp x9,x10
 b.ne wtl_argument_error
 stp x19,x30,[sp,#-16]!
 mov x19,x0
 ldr x0,[x19,#16]
 cmn x0,#1
 b.eq wtl_release_file
 /* Exactly one actual Unlock, ignored result, no EINTR retry. */
 mov x1,#8
 mov x8,#32
 svc #0
wtl_release_file:
 mov x0,x19
 ldp x19,x30,[sp],#16
 b wtl_release
.size trnm_worker_task_lock_release_v1,.-trnm_worker_task_lock_release_v1

wtl_argument_error:
 WTL_CONST x0,ABITAG
 ret
.type wtl_map,%function
wtl_map:
 mov x0,#0
 mov x2,#3
 mov x3,#0x22
 mov x4,#-1
 mov x5,#0
 mov x8,#222
 svc #0
 ret
.size wtl_map,.-wtl_map

/* Private direct-backend support. Original HIA calls are rebound only to these
 * source-owned definitions; the final owner has no dynamic runtime imports.
 */
.global wtl_memcpy
.hidden wtl_memcpy
.type wtl_memcpy,%function
wtl_memcpy:
 mov x9,#0
wtl_memcpy_next:
 cmp x9,x2
 b.hs wtl_memcpy_done
 ldrb w10,[x1,x9]
 strb w10,[x0,x9]
 add x9,x9,#1
 b wtl_memcpy_next
wtl_memcpy_done:
 ret
.size wtl_memcpy,.-wtl_memcpy

.global wtl_abort
.hidden wtl_abort
.type wtl_abort,%function
wtl_abort:
 b wtl_file_fatal
.size wtl_abort,.-wtl_abort

.section .wtl_lock_rx,"ax",@progbits
.balign 4096
.hidden wtl_lock_image
wtl_lock_image:
.incbin "lock-image.rx"
.section .wtl_lock_rw,"aw",@progbits
.balign 4096
.incbin "lock-image.rw"
.section .note.GNU-stack,"",@progbits
