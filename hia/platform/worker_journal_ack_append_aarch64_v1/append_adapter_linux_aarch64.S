/* Callable Linux AArch64 append transaction. The original HIA policy owns
 * JSON and Unicode admission. File and reader operations share one image. */
.text
.include "directory_macros.inc"
.include "reader_offsets.inc"
.macro WJA_MAIN_SAVE
 sub sp,sp,#2496
 add x17,sp,#2400
 stp x19,x20,[x17]
 stp x21,x22,[x17,#16]
 stp x23,x24,[x17,#32]
 stp x25,x26,[x17,#48]
 stp x27,x28,[x17,#64]
 stp x29,x30,[x17,#80]
.endm
.macro WJA_MAIN_RESTORE
 add x17,sp,#2400
 ldp x19,x20,[x17]
 ldp x21,x22,[x17,#16]
 ldp x23,x24,[x17,#32]
 ldp x25,x26,[x17,#48]
 ldp x27,x28,[x17,#64]
 ldp x29,x30,[x17,#80]
 add sp,sp,#2496
 ret
.endm
.set STDIOTAG,0x100000000
.set SEMANTICTAG,0x300000000
.set ABITAG,0x400000000
.set ALLOCTAG,0x500000000
.set JSONTAG,0x900000000
.set APPEND_MAGIC,0x0031305050414a57
.globl trnm_worker_journal_append_v1
.type trnm_worker_journal_append_v1,%function
trnm_worker_journal_append_v1:
 cbz x4,wja_abi_error
 tbnz x1,#63,wja_abi_error
 tbnz x3,#63,wja_abi_error
 cbnz x0,wja_path_pointer_ok
 cbnz x1,wja_abi_error
wja_path_pointer_ok:
 cbnz x2,wja_line_pointer_ok
 cbnz x3,wja_abi_error
wja_line_pointer_ok:
 WJA_MAIN_SAVE
 stp x0,x1,[sp]
 stp x2,x3,[sp,#16]
 str x4,[sp,#32]
 str xzr,[sp,#40]
 stp xzr,xzr,[sp,#48]
 str xzr,[sp,#104]
 str xzr,[sp,#112]
 stp xzr,xzr,[x4]
 stp xzr,xzr,[x4,#16]
 stp xzr,xzr,[x4,#32]
 stp xzr,xzr,[x4,#48]
 WJL_CONST x9,APPEND_MAGIC
 str x9,[x4]
 /* Complete CR/LF admission precedes JSON parsing and filesystem effects. */
 ldp x0,x1,[sp,#16]
 add x2,sp,#160
 mov x3,#64
 add x4,sp,#224
 mov x5,#2048
 str xzr,[sp,#224]
 bl f0
 cbz x0,wja_parent
 cmp x0,#25
 b.eq wja_line_break_error
 mov x1,#1
 b wja_json_error

wja_parent:
 ldp x0,x1,[sp]
 bl wjl_parent_length
 cbnz x0,wja_parent_prefix
 adr x9,wja_dot
 mov x0,#1
 b wja_parent_selected
wja_parent_prefix:
 ldr x9,[sp]
wja_parent_selected:
 stp x9,x0,[sp,#72]
 add x1,x0,#1
 tbnz x1,#63,wja_allocation_capacity
 str x1,[sp,#64]
 mov x0,#0
 mov x2,#3
 mov x3,#0x22
 mov x4,#-1
 mov x5,#0
 mov x8,#222
 svc #0
 cmn x0,#4095
 b.cs wja_allocation_errno
 str x0,[sp,#56]
 ldp x9,x10,[sp,#72]
 mov x11,#0
wja_parent_copy:
 cmp x11,x10
 b.hs wja_parent_copied
 ldrb w12,[x9,x11]
 strb w12,[x0,x11]
 add x11,x11,#1
 b wja_parent_copy
wja_parent_copied:
 strb wzr,[x0,x10]
 str x0,[sp,#72]
 mov x1,x10
 bl wjl_create_dirs
 cbnz x0,wja_cleanup
 ldp x0,x1,[sp]
 mov x2,#1
 mov x3,#1
 add x4,sp,#40
 bl wja_file_open
 cbnz x0,wja_cleanup
 ldr x0,[sp,#40]
 mov x1,#1
 bl wja_file_lock
 cbnz x0,wja_cleanup
 ldr x0,[sp,#40]
 bl wja_file_check
 cbnz x0,wja_cleanup
 ldr x0,[sp,#40]
 add x1,sp,#48
 add x2,sp,#136
 bl wja_read_locked
 cbz x0,wja_read_view
 WJL_CONST x9,0x600000000
 cmp x0,x9
 b.ne wja_cleanup
 ldr x9,[sp,#32]
 ldp x10,x11,[sp,#136]
 stp x10,x11,[x9,#48]
 b wja_cleanup

wja_read_view:
 ldr x0,[sp,#48]
 add x1,sp,#88
 add x2,sp,#96
 bl wja_reader_view
 cbnz x0,wja_cleanup
wja_history:
 ldp x19,x20,[sp,#88]
 ldr x21,[sp,#112]
 cmp x21,x20
 b.hs wja_history_complete
 mov x22,x21
wja_find_lf:
 cmp x22,x20
 b.hs wja_internal_error
 ldrb w9,[x19,x22]
 cmp w9,#10
 b.eq wja_history_span
 add x22,x22,#1
 b wja_find_lf
wja_history_span:
 add x9,x22,#1
 str x9,[sp,#112]
 mov x1,x22
 cmp x1,x21
 b.eq wja_history_ready
 sub x9,x1,#1
 ldrb w10,[x19,x9]
 cmp w10,#13
 b.ne wja_history_ready
 sub x1,x1,#1
wja_history_ready:
 sub x1,x1,x21
 add x0,x19,x21
 add x2,sp,#160
 mov x3,#64
 add x4,sp,#224
 mov x5,#2048
 mov x9,#1
 str x9,[sp,#224]
 bl f0
 cbz x0,wja_history_record
 cmp x0,#24
 b.eq wja_history
 mov x1,#2
 b wja_json_error
wja_history_record:
 ldr x9,[sp,#104]
 add x9,x9,#1
 str x9,[sp,#104]
 b wja_history

wja_history_complete:
 ldr x9,[sp,#104]
 WJL_CONST x10,100000
 cmp x9,x10
 b.hs wja_record_capacity
 ldr x9,[sp,#96]
 ldr x10,[sp,#24]
 adds x9,x9,x10
 b.cs wja_length_overflow
 adds x9,x9,#1
 b.cs wja_length_overflow
 mov x10,#67108864
 cmp x9,x10
 b.hi wja_byte_capacity
 ldr x0,[sp,#40]
 ldr x0,[x0,#16]
 mov x1,#0
 mov x2,#2
 mov x8,#62
 svc #0
 tbnz x0,#63,wja_stdio_errno
 ldr x0,[sp,#40]
 ldr x0,[x0,#16]
 ldp x1,x2,[sp,#16]
 bl wja_write_all
 cbnz x0,wja_cleanup
 ldr x0,[sp,#40]
 ldr x0,[x0,#16]
 adr x1,wja_newline
 mov x2,#1
 bl wja_write_all
 cbnz x0,wja_cleanup
 ldr x0,[sp,#40]
 ldr x0,[x0,#16]
 bl wja_sync_fd
 cbnz x0,wja_cleanup
 ldr x0,[sp,#40]
 bl wja_file_check
 cbnz x0,wja_cleanup
 ldr x0,[sp,#72]
 bl wja_sync_parent
 b wja_cleanup

wja_json_error:
 cmp x0,#1
 b.lo wja_internal_error
 cmp x0,#23
 b.hi wja_internal_error
 ldr x9,[sp,#32]
 str x1,[x9,#40]
 ldp x10,x11,[sp,#200]
 stp x10,x11,[x9,#8]
 ldr x10,[sp,#184]
 str x10,[x9,#24]
 str x0,[x9,#32]
 WJL_CONST x10,JSONTAG
 orr x0,x0,x10
 b wja_cleanup
wja_line_break_error:
 WJL_CONST x0,SEMANTICTAG+11
 b wja_cleanup
wja_record_capacity:
 WJL_CONST x0,SEMANTICTAG+10
 b wja_cleanup
wja_length_overflow:
 WJL_CONST x0,SEMANTICTAG+12
 b wja_cleanup
wja_byte_capacity:
 WJL_CONST x0,SEMANTICTAG+8
 b wja_cleanup
wja_stdio_errno:
 neg x0,x0
 WJL_CONST x9,STDIOTAG
 orr x0,x0,x9
 b wja_cleanup
wja_allocation_capacity:
 mov x0,#-12
wja_allocation_errno:
 neg x0,x0
 WJL_CONST x9,ALLOCTAG
 orr x0,x0,x9
 b wja_cleanup
wja_internal_error:
 WJL_CONST x0,ABITAG
wja_cleanup:
 str x0,[sp,#128]
 ldr x0,[sp,#48]
 cbz x0,wja_cleanup_file
 bl wja_reader_release
 cbz x0,wja_cleanup_file
 ldr x9,[sp,#128]
 cbnz x9,wja_cleanup_file
 str x0,[sp,#128]
wja_cleanup_file:
 ldr x0,[sp,#40]
 cbz x0,wja_cleanup_parent
 bl wja_file_release
 cbz x0,wja_cleanup_parent
 ldr x9,[sp,#128]
 cbnz x9,wja_cleanup_parent
 str x0,[sp,#128]
wja_cleanup_parent:
 ldr x0,[sp,#56]
 cbz x0,wja_return
 ldr x1,[sp,#64]
 mov x8,#215
 svc #0
 cbz x0,wja_return
 ldr x9,[sp,#128]
 cbnz x9,wja_return
 neg x0,x0
 WJL_CONST x9,ALLOCTAG
 orr x0,x0,x9
 str x0,[sp,#128]
wja_return:
 ldr x0,[sp,#128]
 WJA_MAIN_RESTORE
.size trnm_worker_journal_append_v1,.-trnm_worker_journal_append_v1
wja_abi_error:
 WJL_CONST x0,ABITAG
 ret

/* Each original write_all call retains its own complete slice boundary. */
.type wja_write_all,%function
wja_write_all:
 WJL_SAVE 0
 mov x19,x0
 mov x20,x1
 mov x21,x2
wja_write_more:
 cbz x21,wja_write_done
 mov x0,x19
 mov x1,x20
 mov x2,x21
 mov x8,#64
 svc #0
 cmn x0,#4
 b.eq wja_write_more
 tbnz x0,#63,wja_write_errno
 cbz x0,wja_write_zero
 add x20,x20,x0
 sub x21,x21,x0
 b wja_write_more
wja_write_done:
 mov x0,#0
 b wja_write_return
wja_write_zero:
 WJL_CONST x0,STDIOTAG+0x10000
 b wja_write_return
wja_write_errno:
 neg x0,x0
 WJL_CONST x9,STDIOTAG
 orr x0,x0,x9
wja_write_return:
 WJL_RESTORE 0
.size wja_write_all,.-wja_write_all

.type wja_sync_fd,%function
wja_sync_fd:
 mov x9,x0
wja_sync_retry:
 mov x0,x9
 mov x8,#82
 svc #0
 cmn x0,#4
 b.eq wja_sync_retry
 tbz x0,#63,wja_sync_ok
 neg x0,x0
 WJL_CONST x9,STDIOTAG
 orr x0,x0,x9
 ret
wja_sync_ok:
 mov x0,#0
 ret
.size wja_sync_fd,.-wja_sync_fd

.type wja_sync_parent,%function
wja_sync_parent:
 WJL_SAVE 0
 mov x19,x0
wja_parent_open:
 mov x0,#-100
 mov x1,x19
 mov x2,#0x80000
 mov x3,#0
 mov x8,#56
 svc #0
 cmn x0,#4
 b.eq wja_parent_open
 tbnz x0,#63,wja_parent_errno
 mov x19,x0
 bl wja_sync_fd
 mov x20,x0
 mov x0,x19
 bl wja_file_close
 mov x0,x20
 b wja_parent_return
wja_parent_errno:
 neg x0,x0
 WJL_CONST x9,STDIOTAG
 orr x0,x0,x9
wja_parent_return:
 WJL_RESTORE 0
.size wja_sync_parent,.-wja_sync_parent

wja_dot:
 .asciz "."
wja_newline:
 .byte 10
.balign 4
/* Exact published ARM directory helper instructions; only .org directives
 * are removed from their independent owner layout. */
.include "directory_helpers.inc"
.section .wja_read_rx,"ax",@progbits
.balign 4096
.globl wja_reader_image
.hidden wja_reader_image
wja_reader_image:
.incbin "reader-image.rx"
.section .wja_read_rw,"aw",@progbits
.balign 4096
.globl wja_reader_state
.hidden wja_reader_state
wja_reader_state:
.incbin "reader-image.rw"
.set shared_statx_state,wja_reader_state
.section .note.GNU-stack,"",@progbits
