/* Linux AArch64 atomic journal replacement. The original filesystem and
 * entropy order is retained; ordinary transport uses the separately qualified
 * stdio image while metadata uses the unchanged callable File image. */
.arch armv8-a
.text
.equ STDIOTAG,0x100000000
.equ SEMANTICTAG,0x300000000
.equ ABITAG,0x400000000
.equ ALLOCTAG,0x500000000
.equ ENTROPYOSTAG,0x700000000
.equ ENTROPYINTERNALTAG,0x800000000
.macro IMM reg,value
 movz \reg,#((\value)&0xffff)
 movk \reg,#(((\value)>>16)&0xffff),lsl #16
 movk \reg,#(((\value)>>32)&0xffff),lsl #32
 movk \reg,#(((\value)>>48)&0xffff),lsl #48
.endm
.macro SAVE local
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
.macro RESTORE local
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
.macro ADDRESS reg,label
 adrp \reg,\label
 add \reg,\reg,:lo12:\label
.endm

.globl _start
.hidden _start
.type _start,%function
_start:
 mov x29,#0
 mov x30,#0
 mov x5,x0
 ldr x1,[sp]
 add x2,sp,#8
 mov x6,sp
 mov x3,#0
 mov x4,#0
 ADDRESS x0,wjw_main
 bl __libc_start_main
 brk #0
.size _start,.-_start

/* The original request and response protocol, with one buffered input owner. */
.type wjw_main,%function
wjw_main:
 SAVE 8480
 mov x19,x0
 bl wjw_file_init
 cmp x19,#1
 b.ne .Lnormal_bad_initial
 mov x19,#0
 mov x20,#0
 add x23,sp,#256
 stp xzr,xzr,[x23]
.Lnormal_request:
 mov x0,x23
 mov x1,sp
 mov x2,#1
 bl wjw_file_stdin
 cbz x0,.Lnormal_success
 cmp x0,#1
 b.ne .Lnormal_bad
 add x1,sp,#1
 mov x2,#31
 bl wjw_read_exact
 cmp w0,#1
 b.ne .Lnormal_bad
 ldr x9,[sp]
 cmp x9,#1
 b.ne .Lnormal_bad
 ldr x9,[sp,#24]
 cbnz x9,.Lnormal_bad
 ldr x21,[sp,#8]
 adds x21,x21,#1
 b.eq .Lnormal_resource
 tbnz x21,#63,.Lnormal_resource
 mov x0,#0
 mov x1,x21
 mov x2,#3
 mov x3,#0x22
 mov x4,#-1
 mov x5,#0
 mov x8,#222
 svc #0
 cmn x0,#4095
 b.cs .Lnormal_resource
 mov x19,x0
 mov x1,x19
 ldr x2,[sp,#8]
 bl wjw_read_exact
 cmp w0,#1
 b.ne .Lnormal_bad
 ldr x22,[sp,#16]
 tbnz x22,#63,.Lnormal_resource
 cbnz x22,.Lnormal_data_nonempty
 mov x22,#1
.Lnormal_data_nonempty:
 mov x0,#0
 mov x1,x22
 mov x2,#3
 mov x3,#0x22
 mov x4,#-1
 mov x5,#0
 mov x8,#222
 svc #0
 cmn x0,#4095
 b.cs .Lnormal_resource
 mov x20,x0
 mov x1,x20
 ldr x2,[sp,#16]
 bl wjw_read_exact
 cmp w0,#1
 b.ne .Lnormal_bad
 mov x0,x19
 ldr x1,[sp,#8]
 mov x2,x20
 ldr x3,[sp,#16]
 bl trnm_worker_journal_atomic_write_v1
 str x0,[sp,#40]
 mov w24,#0
 bl wjw_normal_unmap
 cbnz w0,.Lnormal_resource
 IMM x9,0x3145544952574a57
 str x9,[sp,#32]
 stp xzr,xzr,[sp,#48]
 add x0,sp,#32
 mov x1,#32
 bl wjw_file_stdout
 cbnz x0,.Lnormal_resource
 b .Lnormal_request
.Lnormal_success:
 mov w24,#0
 b .Lnormal_exit
.Lnormal_bad_initial:
 mov x19,#0
 mov x20,#0
.Lnormal_bad:
 mov w24,#64
 b .Lnormal_exit
.Lnormal_resource:
 mov w24,#71
.Lnormal_exit:
 bl wjw_normal_unmap
 cbz w0,.Lnormal_return
 mov w24,#71
.Lnormal_return:
 mov w0,w24
 RESTORE 8480
.size wjw_main,.-wjw_main

/* These normal-only helpers intentionally clear live mapping registers. */
.type wjw_normal_unmap,%function
wjw_normal_unmap:
 stp x29,x30,[sp,#-16]!
 stp x25,x26,[sp,#-16]!
 mov w25,#0
 cbz x20,.Lnormal_unmap_path
 mov x0,x20
 mov x1,x22
 mov x8,#215
 svc #0
 cbz x0,.Lnormal_unmap_data_ok
 mov w25,#1
.Lnormal_unmap_data_ok:
 mov x20,#0
.Lnormal_unmap_path:
 cbz x19,.Lnormal_unmap_done
 mov x0,x19
 mov x1,x21
 mov x8,#215
 svc #0
 cbz x0,.Lnormal_unmap_path_ok
 mov w25,#1
.Lnormal_unmap_path_ok:
 mov x19,#0
.Lnormal_unmap_done:
 mov w0,w25
 ldp x25,x26,[sp],#16
 ldp x29,x30,[sp],#16
 ret
.size wjw_normal_unmap,.-wjw_normal_unmap
.type wjw_read_exact,%function
wjw_read_exact:
 SAVE 0
 mov x25,x1
 mov x26,x2
.Lread_exact_loop:
 cbz x26,.Lread_exact_ok
 mov x0,x23
 mov x1,x25
 mov x2,x26
 bl wjw_file_stdin
 cmn x0,#4
 b.eq .Lread_exact_loop
 cmp x0,#0
 b.le .Lread_exact_bad
 add x25,x25,x0
 sub x26,x26,x0
 b .Lread_exact_loop
.Lread_exact_ok:
 mov w0,#1
 b .Lread_exact_return
.Lread_exact_bad:
 mov w0,#0
.Lread_exact_return:
 RESTORE 0
.size wjw_read_exact,.-wjw_read_exact

/* Four borrowed arguments. No caller allocation is written or retained. */
.globl trnm_worker_journal_atomic_write_v1
.type trnm_worker_journal_atomic_write_v1,%function
trnm_worker_journal_atomic_write_v1:
 tbnz x1,#63,wjw_abi_error
 tbnz x3,#63,wjw_abi_error
 cbz x1,.Latomic_path_valid
 cbz x0,wjw_abi_error
.Latomic_path_valid:
 cbz x3,.Latomic_data_valid
 cbz x2,wjw_abi_error
.Latomic_data_valid:
 SAVE 128
 mov x19,x0
 mov x20,x1
 mov x21,x2
 mov x22,x3
 mov x23,#0
 mov x24,#-1
 mov x2,sp
 bl wjw_path_parts
 cbz w0,.Latomic_filename
 add x0,sp,#32
 bl wjw_entropy_fill16
 cbnz x0,.Latomic_return
 /* Filename and entropy precede path construction and CString rejection. */
 ldr x9,[sp,#16]
 ldr x10,[sp,#24]
 cbz x10,.Latomic_parent_length
 mov x9,#1
.Latomic_parent_length:
 str x9,[sp,#96]
 adds x10,x20,x9
 b.cs .Latomic_capacity
 adds x10,x10,x9
 b.cs .Latomic_capacity
 ldr x11,[sp,#8]
 adds x10,x10,x11
 b.cs .Latomic_capacity
 adds x10,x10,#43
 b.cs .Latomic_capacity
 tbnz x10,#63,.Latomic_capacity
 str x10,[sp,#48]
 mov x0,#0
 mov x1,x10
 mov x2,#3
 mov x3,#0x22
 mov x4,#-1
 mov x5,#0
 mov x8,#222
 svc #0
 cmn x0,#4095
 b.cs .Latomic_alloc_errno
 mov x23,x0
 str x0,[sp,#88]
 mov x1,x19
 mov x2,x20
 bl wjw_copy_bytes
 strb wzr,[x0],#1
 str x0,[sp,#56]
 ldr x9,[sp,#24]
 cbz x9,.Latomic_parent_copy
 mov w9,#46
 strb w9,[x0],#1
 b .Latomic_parent_copied
.Latomic_parent_copy:
 mov x1,x19
 ldr x2,[sp,#16]
 bl wjw_copy_bytes
.Latomic_parent_copied:
 strb wzr,[x0],#1
 str x0,[sp,#64]
 ldr x1,[sp,#56]
 ldr x2,[sp,#96]
 bl wjw_copy_bytes
 ldurb w9,[x0,#-1]
 cmp w9,#47
 b.eq .Latomic_joined_parent
 mov w9,#47
 strb w9,[x0],#1
.Latomic_joined_parent:
 mov w9,#46
 strb w9,[x0],#1
 ldr x9,[sp]
 add x1,x19,x9
 ldr x2,[sp,#8]
 bl wjw_copy_bytes
 mov w9,#46
 strb w9,[x0],#1
 add x1,sp,#32
 ADDRESS x2,wjw_hex
 mov x3,#16
.Latomic_hex_loop:
 ldrb w9,[x1],#1
 lsr w10,w9,#4
 ldrb w10,[x2,x10]
 strb w10,[x0],#1
 and w9,w9,#15
 ldrb w9,[x2,x9]
 strb w9,[x0],#1
 subs x3,x3,#1
 b.ne .Latomic_hex_loop
 IMM x9,0x706d742e
 str w9,[x0],#4
 strb wzr,[x0]
 ldr x1,[sp,#64]
 sub x2,x0,x1
 str x2,[sp,#72]
.Latomic_nul_scan:
 ldrb w9,[x1],#1
 cbz w9,.Latomic_nul
 subs x2,x2,#1
 b.ne .Latomic_nul_scan
.Latomic_open:
 mov x0,#-100
 ldr x1,[sp,#64]
 IMM x2,0x880c1
 mov x3,#384
 mov x8,#56
 svc #0
 cmn x0,#4
 b.eq .Latomic_open
 tbnz x0,#63,.Latomic_stdio_without_file
 mov x24,x0
.Latomic_write_loop:
 cbz x22,.Latomic_sync
 mov x0,x24
 mov x1,x21
 mov x2,x22
 mov x8,#64
 svc #0
 cmn x0,#4
 b.eq .Latomic_write_loop
 tbnz x0,#63,.Latomic_stdio_with_file
 cbz x0,.Latomic_write_zero
 add x21,x21,x0
 sub x22,x22,x0
 b .Latomic_write_loop
.Latomic_sync:
 mov x0,x24
 bl wjw_sync_all
 tbnz x0,#63,.Latomic_stdio_with_file
 ldr x0,[sp,#64]
 mov x1,x24
 bl wjw_check_named_fd
 cbnz x0,.Latomic_cleanup_error
 mov x0,#-100
 ldr x1,[sp,#64]
 mov x2,#-100
 ldr x3,[sp,#88]
 mov x8,#38
 svc #0
 tbnz x0,#63,.Latomic_stdio_with_file
 ldr x0,[sp,#88]
 mov x1,x24
 bl wjw_check_named_fd
 cbnz x0,.Latomic_cleanup_error
.Latomic_parent_open:
 mov x0,#-100
 ldr x1,[sp,#56]
 mov x2,#0x80000
 mov x3,#438
 mov x8,#56
 svc #0
 cmn x0,#4
 b.eq .Latomic_parent_open
 tbnz x0,#63,.Latomic_stdio_with_file
 str x0,[sp,#104]
 bl wjw_sync_all
 str x0,[sp,#80]
 ldr x0,[sp,#104]
 bl wjw_file_close
 ldr x0,[sp,#80]
 tbnz x0,#63,.Latomic_stdio_with_file
 mov x0,#0
 b .Latomic_drop_file
.Latomic_write_zero:
 IMM x0,SEMANTICTAG+12
 b .Latomic_cleanup_error
.Latomic_stdio_with_file:
 neg x0,x0
 IMM x9,STDIOTAG
 orr x0,x0,x9
.Latomic_cleanup_error:
 str x0,[sp,#80]
 mov x0,#-100
 ldr x1,[sp,#64]
 mov x2,#0
 mov x8,#35
 svc #0
 ldr x0,[sp,#80]
.Latomic_drop_file:
 str x0,[sp,#80]
 mov x0,x24
 bl wjw_file_close
 ldr x0,[sp,#80]
 b .Latomic_unmap
.Latomic_stdio_without_file:
 neg x0,x0
 IMM x9,STDIOTAG
 orr x0,x0,x9
 b .Latomic_unmap
.Latomic_nul:
 IMM x0,SEMANTICTAG+6
.Latomic_unmap:
 str x0,[sp,#80]
 mov x0,x23
 ldr x1,[sp,#48]
 mov x8,#215
 svc #0
 cbnz x0,wjw_abort
 ldr x0,[sp,#80]
 b .Latomic_return
.Latomic_alloc_errno:
 neg x0,x0
 IMM x9,ALLOCTAG
 orr x0,x0,x9
 b .Latomic_return
.Latomic_capacity:
 IMM x0,ALLOCTAG+12
 b .Latomic_return
.Latomic_filename:
 IMM x0,SEMANTICTAG+11
.Latomic_return:
 RESTORE 128
.size trnm_worker_journal_atomic_write_v1,.-trnm_worker_journal_atomic_write_v1
wjw_abi_error:
 IMM x0,ABITAG
 ret

.type wjw_copy_bytes,%function
wjw_copy_bytes:
 cbz x2,.Lcopy_done
.Lcopy_loop:
 ldrb w9,[x1],#1
 strb w9,[x0],#1
 subs x2,x2,#1
 b.ne .Lcopy_loop
.Lcopy_done:
 ret
.size wjw_copy_bytes,.-wjw_copy_bytes
.type wjw_sync_all,%function
wjw_sync_all:
 mov x9,x0
.Lsync_all_retry:
 mov x0,x9
 mov x8,#82
 svc #0
 cmn x0,#4
 b.eq .Lsync_all_retry
 ret
.size wjw_sync_all,.-wjw_sync_all

/* File metadata retains normalized dev0, ino8 and mode24 fields. */
.type wjw_check_named_fd,%function
wjw_check_named_fd:
 SAVE 304
 mov x19,x0
 mov x20,x1
 mov x0,#-100
 mov x1,x19
 mov x2,#0x100
 mov x3,sp
 bl wjw_file_metadata
 tbnz x0,#63,.Lnamed_errno
 mov x0,x20
 ADDRESS x1,wjw_empty
 mov x2,#0x1000
 add x3,sp,#144
 bl wjw_file_metadata
 tbnz x0,#63,.Lnamed_errno
 ldr w9,[sp,#24]
 and w9,w9,#0xf000
 cmp w9,#0x8000
 b.ne .Lnamed_not_regular
 ldr x9,[sp]
 ldr x10,[sp,#144]
 cmp x9,x10
 b.ne .Lnamed_replaced
 ldr x9,[sp,#8]
 ldr x10,[sp,#152]
 cmp x9,x10
 b.ne .Lnamed_replaced
 mov x0,#0
 b .Lnamed_return
.Lnamed_errno:
 neg x0,x0
 IMM x9,STDIOTAG
 orr x0,x0,x9
 b .Lnamed_return
.Lnamed_not_regular:
 IMM x0,SEMANTICTAG+3
 b .Lnamed_return
.Lnamed_replaced:
 IMM x0,SEMANTICTAG+4
.Lnamed_return:
 RESTORE 304
.size wjw_check_named_fd,.-wjw_check_named_fd

/* Original raw Unix Path basename and nonempty-parent-or-dot selection. */
.type wjw_path_parts,%function
wjw_path_parts:
 stp x29,x30,[sp,#-16]!
 cbz x1,.Lno_filename
 ldrb w9,[x0]
 cmp w9,#47
 cset x8,eq
 mov x9,x1
 bl wjw_trim_back
 cmp x9,x8
 b.ls .Lno_filename
 mov x10,x9
 mov x11,x9
.Lfind_start:
 cmp x11,x8
 b.ls .Lfound_start
 sub x16,x11,#1
 ldrb w16,[x0,x16]
 cmp w16,#47
 b.eq .Lfound_start
 sub x11,x11,#1
 b .Lfind_start
.Lfound_start:
 sub x12,x10,x11
 cmp x12,#1
 b.ne .Lmaybe_parent
 ldrb w16,[x0,x11]
 cmp w16,#46
 b.eq .Lno_filename
 b .Lpath_named
.Lmaybe_parent:
 cmp x12,#2
 b.ne .Lpath_named
 ldrh w16,[x0,x11]
 mov w17,#0x2e2e
 cmp w16,w17
 b.eq .Lno_filename
.Lpath_named:
 mov x13,x11
 mov x9,x11
 bl wjw_trim_back
 str x13,[x2]
 sub x10,x10,x13
 str x10,[x2,#8]
 str x9,[x2,#16]
 cmp x9,#0
 cset x11,eq
 str x11,[x2,#24]
 mov w0,#1
 b .Lpath_parts_return
.Lno_filename:
 mov w0,#0
.Lpath_parts_return:
 ldp x29,x30,[sp],#16
 ret
.size wjw_path_parts,.-wjw_path_parts
.type wjw_trim_back,%function
wjw_trim_back:
 cmp x9,x8
 b.ls .Ltrim_done
 sub x16,x9,#1
 ldrb w16,[x0,x16]
 cmp w16,#47
 b.eq .Ltrim_one
 cmp w16,#46
 b.ne .Ltrim_done
 cmp x9,#1
 b.eq .Ltrim_done
 sub x16,x9,#2
 ldrb w16,[x0,x16]
 cmp w16,#47
 b.ne .Ltrim_done
.Ltrim_one:
 sub x9,x9,#1
 b wjw_trim_back
.Ltrim_done:
 ret
.size wjw_trim_back,.-wjw_trim_back

/* Retained relaxed function-pointer selection and complete 16-byte fill. */
.type wjw_entropy_fill16,%function
wjw_entropy_fill16:
 SAVE 32
 mov x19,x0
 mov x20,#16
 ADDRESS x9,wjw_getrandom_fn
 ldr x21,[x9]
 cbnz x21,.Lentropy_selected
 mov x0,#0
 ADDRESS x1,wjw_getrandom_name
 bl dlsym
 mov x21,x0
 cbz x21,.Lentropy_not_available
 mov x0,#1
 mov x1,#0
 mov x2,#0
 blr x21
 tbz x0,#63,.Lentropy_cache
 bl __errno_location
 ldr w9,[x0]
 cmp w9,#38
 b.eq .Lentropy_not_available
 cmp w9,#1
 b.ne .Lentropy_cache
.Lentropy_not_available:
 mov x21,#-1
.Lentropy_cache:
 ADDRESS x9,wjw_getrandom_fn
 str x21,[x9]
.Lentropy_selected:
 cmn x21,#1
 b.eq .Lentropy_file_select
.Lentropy_getrandom_loop:
 mov x0,x19
 mov x1,x20
 mov x2,#0
 blr x21
 cmp x0,#0
 b.gt .Lentropy_getrandom_progress
 cmn x0,#1
 b.ne .Lentropy_unexpected
 bl wjw_entropy_errno
 IMM x9,ENTROPYOSTAG+4
 cmp x0,x9
 b.eq .Lentropy_getrandom_loop
 b .Lentropy_return
.Lentropy_getrandom_progress:
 cmp x0,x20
 b.hi .Lentropy_unexpected
 add x19,x19,x0
 sub x20,x20,x0
 cbnz x20,.Lentropy_getrandom_loop
 mov x0,#0
 b .Lentropy_return
.Lentropy_file_select:
 mov x0,x19
 mov x1,x20
 bl wjw_entropy_file
 b .Lentropy_return
.Lentropy_unexpected:
 IMM x0,ENTROPYINTERNALTAG+65538
.Lentropy_return:
 RESTORE 32
.size wjw_entropy_fill16,.-wjw_entropy_fill16

.type wjw_entropy_errno,%function
wjw_entropy_errno:
 stp x29,x30,[sp,#-16]!
 bl __errno_location
 ldr w0,[x0]
 ldp x29,x30,[sp],#16
 cmp w0,#0
 b.le .Lentropy_nonpositive
 IMM x9,ENTROPYOSTAG
 orr x0,x0,x9
 ret
.Lentropy_nonpositive:
 IMM x0,ENTROPYINTERNALTAG+65537
 ret
.size wjw_entropy_errno,.-wjw_entropy_errno

/* The cached descriptor has acquire/release publication; failed initialization
 * restores -1 and wakes waiters before returning the original error. */
.type wjw_entropy_file,%function
wjw_entropy_file:
 SAVE 32
 mov x19,x0
 mov x20,x1
.Lentropy_file_state:
 ADDRESS x9,wjw_random_fd
 ldar w10,[x9]
 cmn w10,#1
 b.eq .Lentropy_file_cas
 cmn w10,#2
 b.eq .Lentropy_file_wait
 mov w21,w10
 b .Lentropy_file_read
.Lentropy_file_cas:
 ldaxr w10,[x9]
 cmn w10,#1
 b.ne .Lentropy_file_cas_changed
 mov w11,#-2
 stlxr w12,w11,[x9]
 cbnz w12,.Lentropy_file_state
 bl wjw_entropy_open_fd
 mov x22,x0
 mov w10,#0x7fffffff
 cmp x0,x10
 b.hi .Lentropy_file_init_error
 ADDRESS x9,wjw_random_fd
 stlr w0,[x9]
 mov w21,w0
 b .Lentropy_file_wake
.Lentropy_file_cas_changed:
 clrex
 b .Lentropy_file_state
.Lentropy_file_init_error:
 ADDRESS x9,wjw_random_fd
 mov w10,#-1
 stlr w10,[x9]
.Lentropy_file_wake:
 mov x0,#98
 ADDRESS x1,wjw_random_fd
 mov x2,#129
 mov w3,#0x7fffffff
 mov x4,#0
 mov x5,#0
 mov x6,#0
 bl syscall
 tbnz x0,#63,wjw_abort
 mov w10,#0x7fffffff
 cmp x22,x10
 b.hi .Lentropy_file_error_return
 b .Lentropy_file_read
.Lentropy_file_wait:
 mov x0,#98
 ADDRESS x1,wjw_random_fd
 mov x2,#128
 mov w3,#-2
 mov x4,#0
 mov x5,#0
 mov x6,#0
 bl syscall
 cbz x0,.Lentropy_file_state
 cmn x0,#1
 b.ne wjw_abort
 bl __errno_location
 ldr w9,[x0]
 cmp w9,#11
 b.ne wjw_abort
 b .Lentropy_file_state
.Lentropy_file_read:
 mov w0,w21
 mov x1,x19
 mov x2,x20
 bl read
 cmp x0,#0
 b.gt .Lentropy_file_progress
 cmn x0,#1
 b.ne .Lentropy_file_unexpected
 bl wjw_entropy_errno
 IMM x9,ENTROPYOSTAG+4
 cmp x0,x9
 b.eq .Lentropy_file_read
 b .Lentropy_file_return
.Lentropy_file_progress:
 cmp x0,x20
 b.hi .Lentropy_file_unexpected
 add x19,x19,x0
 sub x20,x20,x0
 cbnz x20,.Lentropy_file_read
 mov x0,#0
 b .Lentropy_file_return
.Lentropy_file_error_return:
 mov x0,x22
 b .Lentropy_file_return
.Lentropy_file_unexpected:
 IMM x0,ENTROPYINTERNALTAG+65538
.Lentropy_file_return:
 RESTORE 32
.size wjw_entropy_file,.-wjw_entropy_file

/* libc entropy dependencies preserve the original interposition boundary. */
.type wjw_entropy_open_fd,%function
wjw_entropy_open_fd:
 SAVE 32
 ADDRESS x0,wjw_dev_random
 bl wjw_entropy_open_readonly
 mov w9,#0x7fffffff
 cmp x0,x9
 b.hi .Lentropy_open_fd_return
 mov w19,w0
 str w0,[sp]
 mov w9,#1
 strh w9,[sp,#4]
 strh wzr,[sp,#6]
.Lentropy_poll:
 mov x0,sp
 mov x1,#1
 mov w2,#-1
 bl poll
 cmp w0,#0
 b.ge .Lentropy_poll_success
 bl wjw_entropy_errno
 IMM x9,ENTROPYOSTAG+4
 cmp x0,x9
 b.eq .Lentropy_poll
 mov x20,x0
 b .Lentropy_poll_close
.Lentropy_poll_success:
 cmp w0,#1
 b.ne wjw_abort
 mov x20,#0
.Lentropy_poll_close:
 mov w0,w19
 bl close
 cbnz x20,.Lentropy_poll_error
 ADDRESS x0,wjw_dev_urandom
 bl wjw_entropy_open_readonly
 b .Lentropy_open_fd_return
.Lentropy_poll_error:
 mov x0,x20
.Lentropy_open_fd_return:
 RESTORE 32
.size wjw_entropy_open_fd,.-wjw_entropy_open_fd
.type wjw_entropy_open_readonly,%function
wjw_entropy_open_readonly:
 SAVE 0
 mov x19,x0
.Lentropy_open_retry:
 mov x0,x19
 mov x1,#0x80000
 mov x2,#0
 bl open
 cmp w0,#0
 b.ge .Lentropy_open_ok
 bl wjw_entropy_errno
 IMM x9,ENTROPYOSTAG+4
 cmp x0,x9
 b.eq .Lentropy_open_retry
 RESTORE 0
.Lentropy_open_ok:
 mov w0,w0
 RESTORE 0
.size wjw_entropy_open_readonly,.-wjw_entropy_open_readonly
wjw_abort:
 bl abort
 brk #0

.section .rodata
wjw_hex: .ascii "0123456789abcdef"
wjw_empty: .byte 0
wjw_getrandom_name: .asciz "getrandom"
wjw_dev_random: .asciz "/dev/random"
wjw_dev_urandom: .asciz "/dev/urandom"
.section .data
.balign 8
wjw_getrandom_fn: .quad 0
wjw_random_fd: .word -1

/* The exact callable File image can be shared with the existing lock head. */
.section .wjf_rx,"ax",%progbits
.balign 4096
.globl wjw_file_image
.hidden wjw_file_image
wjw_file_image:
 .incbin "worker_journal_file.rx"
.set wjw_file_metadata,wjw_file_image+2300
.set wjw_file_close,wjw_file_image+2768
.section .wjf_rw,"aw",%progbits
.balign 4096
.globl wjw_file_state
.hidden wjw_file_state
wjw_file_state:
 .zero 4096

/* Ordinary transport alone uses the independently qualified stdio image.
 * No metadata or journal ownership operation uses this additional cache. */
.section .wjs_rx,"ax",%progbits
.balign 4096
.hidden wjw_stdio_image
wjw_stdio_image:
 .incbin "worker_journal_stdio.rx"
.set wjw_file_init,wjw_stdio_image+5292
.set wjw_file_stdin,wjw_stdio_image+4892
.set wjw_file_stdout,wjw_stdio_image+5072
.section .wjs_rw,"aw",%progbits
.balign 4096
.hidden wjw_stdio_state
wjw_stdio_state:
 .zero 4096
.section .note.GNU-stack,"",%progbits
