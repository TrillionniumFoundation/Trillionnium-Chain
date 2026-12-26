/* AArch64 private file owner for TaskLock composition.
 * Linux system calls only; paths remain borrowed raw Unix bytes.
 * Status and owner fields follow the retained Worker file contract.
 */
.arch armv8-a
.text
.equ FILE_MAGIC, 0x31454c49464a5754
.equ PATH_AT, 256
.equ RX_BYTES, 8192
.equ IMAGE_HEADER_BYTES, 232
.equ STDIO_TAG, 0x100000000
.equ RUSTIX_TAG, 0x200000000
.equ SEMANTIC_TAG, 0x300000000
.equ ABI_TAG, 0x400000000
.equ ALLOC_TAG, 0x500000000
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
.macro CHECK_OWNER failure
 cbz x0,\failure
 ldr x9,[x0]
 IMM x10,FILE_MAGIC
 cmp x9,x10
 b.ne \failure
.endm
.balign 4
.type wjfa_open,%function
wjfa_open:
 cmp x2,#1
 b.hi wjfa_abi_error
 cmp x3,#1
 b.hi wjfa_abi_error
 cbz x4,wjfa_abi_error
 tbnz x1,#63,wjfa_abi_error
 cbz x1,.Lopen_path_valid
 cbz x0,wjfa_abi_error
 mov x9,#0
.Lopen_nul_scan:
 ldrb w10,[x0,x9]
 cbz w10,.Lopen_nul
 add x9,x9,#1
 cmp x9,x1
 b.lo .Lopen_nul_scan
.Lopen_path_valid:
 cbz x3,.Lopen_options_valid
 cbz x2,.Lopen_create_without_write
.Lopen_options_valid:
 adds x9,x1,#257
 b.cs wjfa_abi_error
 tbnz x9,#63,wjfa_abi_error
 SAVE 192
 mov x21,x0
 mov x22,x1
 mov x23,x2
 mov x24,x3
 mov x25,x4
 str x9,[sp,#152]
 mov x0,#0
 mov x1,x9
 mov x2,#3
 mov x3,#0x22
 mov x4,#-1
 mov x5,#0
 mov x8,#222
 svc #0
 cmn x0,#4095
 b.cs .Lopen_alloc_error
 mov x19,x0
 IMM x9,FILE_MAGIC
 str x9,[x19]
 ldr x9,[sp,#152]
 str x9,[x19,#8]
 mov x9,#-1
 str x9,[x19,#16]
 str x22,[x19,#24]
 str x23,[x19,#32]
 str x24,[x19,#40]
 add x9,x19,#PATH_AT
 mov x10,#0
.Lopen_copy:
 cmp x10,x22
 b.hs .Lopen_copy_end
 ldrb w11,[x21,x10]
 strb w11,[x9,x10]
 add x10,x10,#1
 b .Lopen_copy
.Lopen_copy_end:
 strb wzr,[x9,x22]
.Lopen_syscall:
 mov x0,#-100
 add x1,x19,#PATH_AT
 IMM x2,0x88800
 cbz x23,.Lopen_flags_create
 orr x2,x2,#2
.Lopen_flags_create:
 cbz x24,.Lopen_do
 orr x2,x2,#0x40
.Lopen_do:
 mov x3,#0x180
 mov x8,#56
 svc #0
 cmn x0,#4
 b.eq .Lopen_syscall
 tbnz x0,#63,.Lopen_stdio_error
 str x0,[x19,#16]
 adr x1,.Lempty_path
 mov x2,#0x1000
 mov x3,sp
 bl wjfa_metadata
 tbnz x0,#63,.Lopen_stdio_error
 ldr w9,[sp,#24]
 and w9,w9,#0xf000
 cmp w9,#0x8000
 b.ne .Lopen_nonregular
 ldr x9,[sp,#16]
 cmp x9,#1
 b.ne .Lopen_policy
 mov x8,#175
 svc #0
 ldr w9,[sp,#28]
 cmp w0,w9
 b.ne .Lopen_policy
 ldr w9,[sp,#24]
 mov w10,#0x12
 tst w9,w10
 b.ne .Lopen_policy
 ldr x9,[sp]
 str x9,[x19,#56]
 ldr x9,[sp,#8]
 str x9,[x19,#64]
 ldr w9,[sp,#24]
 str x9,[x19,#72]
 ldr x9,[sp,#16]
 str x9,[x19,#80]
 ldr w9,[sp,#28]
 str x9,[x19,#88]
 ldr x9,[sp,#48]
 str x9,[x19,#96]
 str x19,[x25]
 mov x0,#0
 b .Lopen_return
.Lopen_nonregular:
 IMM x0,SEMANTIC_TAG+1
 b .Lopen_cleanup
.Lopen_policy:
 IMM x0,SEMANTIC_TAG+2
 b .Lopen_cleanup
.Lopen_stdio_error:
 neg x0,x0
 mov x9,#STDIO_TAG
 orr x0,x0,x9
.Lopen_cleanup:
 str x0,[sp,#160]
 ldr x0,[x19,#16]
 cmn x0,#1
 b.eq .Lopen_unmap
 bl wjfa_checked_close
.Lopen_unmap:
 mov x0,x19
 ldr x1,[x19,#8]
 mov x8,#215
 svc #0
 cbnz x0,wjfa_fatal
 ldr x0,[sp,#160]
 b .Lopen_return
.Lopen_alloc_error:
 neg x0,x0
 mov x9,#ALLOC_TAG
 orr x0,x0,x9
.Lopen_return:
 RESTORE 192
.Lopen_nul:
 IMM x0,SEMANTIC_TAG+6
 ret
.Lopen_create_without_write:
 IMM x0,SEMANTIC_TAG+7
 ret
.size wjfa_open,.-wjfa_open

.type wjfa_try_lock,%function
wjfa_try_lock:
 CHECK_OWNER wjfa_abi_error
 cmp x1,#1
 b.hi wjfa_abi_error
 cbz x2,wjfa_abi_error
 ldr x9,[x0,#16]
 tbnz x9,#63,wjfa_abi_error
 SAVE 0
 mov x19,x0
 mov x20,x1
 mov x21,x2
 ldr x9,[x19,#104]
 add x9,x9,#1
 str x9,[x19,#104]
 ldr x0,[x19,#16]
 mov x1,#5
 cbz x20,.Ltry_do
 mov x1,#6
.Ltry_do:
 mov x8,#32
 svc #0
 tbnz x0,#63,.Ltry_error
 add x9,x20,#1
 str x9,[x19,#48]
 mov x9,#1
 str x9,[x21]
 mov x0,#0
 b .Ltry_return
.Ltry_error:
 cmn x0,#11
 b.ne .Ltry_rustix
 str xzr,[x21]
 mov x0,#0
 b .Ltry_return
.Ltry_rustix:
 neg x0,x0
 mov x9,#RUSTIX_TAG
 orr x0,x0,x9
.Ltry_return:
 RESTORE 0
.size wjfa_try_lock,.-wjfa_try_lock

.type wjfa_lock_for_io,%function
wjfa_lock_for_io:
 CHECK_OWNER wjfa_abi_error
 cmp x1,#1
 b.hi wjfa_abi_error
 ldr x9,[x0,#16]
 tbnz x9,#63,wjfa_abi_error
 SAVE 80
 mov x19,x0
 mov x20,x1
 ldr x9,[x19,#112]
 add x9,x9,#1
 str x9,[x19,#112]
 mov x0,#1
 mov x1,sp
 mov x8,#113
 svc #0
 cbnz x0,wjfa_fatal
 ldp x9,x10,[sp]
 IMM x11,500000000
 add x10,x10,x11
 IMM x11,1000000000
 cmp x10,x11
 b.lo .Ldeadline_set
 sub x10,x10,x11
 adds x9,x9,#1
 b.vs wjfa_fatal
.Ldeadline_set:
 stp x9,x10,[sp,#16]
.Llock_attempt:
 mov x0,x19
 mov x1,x20
 add x2,sp,#32
 bl wjfa_try_lock
 cbnz x0,.Llock_return
 ldr x9,[sp,#32]
 cbnz x9,.Llock_success
 mov x0,#1
 mov x1,sp
 mov x8,#113
 svc #0
 cbnz x0,wjfa_fatal
 ldr x9,[sp]
 ldr x10,[sp,#16]
 cmp x9,x10
 b.gt .Llock_expired
 b.lt .Llock_sleep
 ldr x9,[sp,#8]
 ldr x10,[sp,#24]
 cmp x9,x10
 b.hs .Llock_expired
.Llock_sleep:
 str xzr,[sp,#40]
 IMM x9,1000000
 str x9,[sp,#48]
.Llock_nanosleep:
 add x0,sp,#40
 add x1,sp,#56
 mov x8,#101
 svc #0
 cbz x0,.Llock_attempt
 cmn x0,#4
 b.ne wjfa_fatal
 ldp x9,x10,[sp,#56]
 stp x9,x10,[sp,#40]
 b .Llock_nanosleep
.Llock_expired:
 IMM x0,SEMANTIC_TAG+5
 b .Llock_return
.Llock_success:
 mov x0,#0
.Llock_return:
 RESTORE 80
.size wjfa_lock_for_io,.-wjfa_lock_for_io

.type wjfa_check_named,%function
wjfa_check_named:
 CHECK_OWNER wjfa_abi_error
 ldr x9,[x0,#16]
 tbnz x9,#63,wjfa_abi_error
 add x1,x0,#PATH_AT
.Lcheck_named_body:
 SAVE 304
 mov x19,x0
 mov x0,#-100
 mov x2,#0x100
 mov x3,sp
 bl wjfa_metadata
 tbnz x0,#63,.Lcheck_stdio
 ldr x0,[x19,#16]
 adr x1,.Lempty_path
 mov x2,#0x1000
 add x3,sp,#144
 bl wjfa_metadata
 tbnz x0,#63,.Lcheck_stdio
 ldr w9,[sp,#24]
 and w9,w9,#0xf000
 cmp w9,#0x8000
 b.ne .Lcheck_not_regular
 ldr x9,[sp]
 ldr x10,[sp,#144]
 cmp x9,x10
 b.ne .Lcheck_replaced
 ldr x9,[sp,#8]
 ldr x10,[sp,#152]
 cmp x9,x10
 b.ne .Lcheck_replaced
 ldr x9,[x19,#120]
 add x9,x9,#1
 str x9,[x19,#120]
 mov x0,#0
 b .Lcheck_return
.Lcheck_stdio:
 neg x0,x0
 mov x9,#STDIO_TAG
 orr x0,x0,x9
 b .Lcheck_return
.Lcheck_not_regular:
 IMM x0,SEMANTIC_TAG+3
 b .Lcheck_return
.Lcheck_replaced:
 IMM x0,SEMANTIC_TAG+4
.Lcheck_return:
 RESTORE 304
.size wjfa_check_named,.-wjfa_check_named

.type wjfa_snapshot,%function
wjfa_snapshot:
 CHECK_OWNER wjfa_abi_error
 cbz x1,wjfa_abi_error
 mov x9,#0
.Lsnapshot_copy:
 ldr x10,[x0,x9]
 str x10,[x1,x9]
 add x9,x9,#8
 cmp x9,#128
 b.lo .Lsnapshot_copy
 mov x0,#0
 ret
.size wjfa_snapshot,.-wjfa_snapshot

.type wjfa_release,%function
wjfa_release:
 CHECK_OWNER wjfa_abi_error
 SAVE 0
 mov x19,x0
 ldr x0,[x19,#16]
 cmn x0,#1
 b.eq .Lrelease_unmap
 bl wjfa_checked_close
 mov x9,#-1
 str x9,[x19,#16]
.Lrelease_unmap:
 mov x0,x19
 ldr x1,[x19,#8]
 mov x8,#215
 svc #0
 tbnz x0,#63,.Lrelease_errno
 mov x0,#0
 b .Lrelease_return
.Lrelease_errno:
 neg x0,x0
 mov x9,#STDIO_TAG
 orr x0,x0,x9
.Lrelease_return:
 RESTORE 0
.size wjfa_release,.-wjfa_release

.type wjfa_check_named_at,%function
wjfa_check_named_at:
 CHECK_OWNER wjfa_abi_error
 ldr x9,[x0,#16]
 tbnz x9,#63,wjfa_abi_error
 tbnz x2,#63,wjfa_abi_error
 cbz x2,.Lnamed_at_valid
 cbz x1,wjfa_abi_error
 mov x9,#0
.Lnamed_at_scan:
 ldrb w10,[x1,x9]
 cbz w10,.Lopen_nul
 add x9,x9,#1
 cmp x9,x2
 b.lo .Lnamed_at_scan
.Lnamed_at_valid:
 SAVE 0
 mov x19,x0
 mov x20,x1
 mov x21,x2
 mov x0,#0
 add x1,x21,#1
 mov x2,#3
 mov x3,#0x22
 mov x4,#-1
 mov x5,#0
 mov x8,#222
 svc #0
 cmn x0,#4095
 b.cs .Lnamed_at_alloc
 mov x22,x0
 mov x9,#0
.Lnamed_at_copy:
 cmp x9,x21
 b.hs .Lnamed_at_copy_end
 ldrb w10,[x20,x9]
 strb w10,[x22,x9]
 add x9,x9,#1
 b .Lnamed_at_copy
.Lnamed_at_copy_end:
 strb wzr,[x22,x21]
 mov x0,x19
 mov x1,x22
 bl .Lcheck_named_body
 mov x23,x0
 mov x0,x22
 add x1,x21,#1
 mov x8,#215
 svc #0
 cbnz x0,wjfa_fatal
 mov x0,x23
 b .Lnamed_at_return
.Lnamed_at_alloc:
 neg x0,x0
 mov x9,#ALLOC_TAG
 orr x0,x0,x9
.Lnamed_at_return:
 RESTORE 0
.size wjfa_check_named_at,.-wjfa_check_named_at

wjfa_abi_error:
 mov x0,#ABI_TAG
 ret

/* dirfd, path, flags, normalized metadata. The six owner fields use the
 * retained offsets: dev0, ino8, nlink16, mode24, uid28 and size48.
 * One process/module byte implements the retained relaxed statx cache.
 */
.type wjfa_metadata,%function
wjfa_metadata:
 SAVE 272
 mov x21,x0
 mov x22,x1
 mov x23,x2
 mov x24,x3
 adr x9,wjfa_statx_state
 ldrb w20,[x9]
 cmp w20,#2
 b.eq .Lmetadata_fallback
 mov x9,#0
.Lmetadata_clear:
 str xzr,[sp,x9]
 add x9,x9,#8
 cmp x9,#256
 b.lo .Lmetadata_clear
 mov x0,x21
 mov x1,x22
 mov x2,x23
 mov x3,#0xfff
 mov x4,sp
 mov x8,#291
 svc #0
 tbnz x0,#63,.Lmetadata_statx_error
 cbnz w20,.Lmetadata_statx_convert
 adr x9,wjfa_statx_state
 mov w10,#1
 strb w10,[x9]
.Lmetadata_statx_convert:
 ldr w9,[sp,#136]
 mov x10,x9
 and x9,x9,#0xfff
 lsl x9,x9,#8
 and x10,x10,#0xfffff000
 lsl x10,x10,#32
 orr x11,x9,x10
 ldr w9,[sp,#140]
 mov x10,x9
 and x9,x9,#0xff
 orr x11,x11,x9
 and x10,x10,#0xffffff00
 lsl x10,x10,#12
 orr x11,x11,x10
 str x11,[x24]
 ldr x9,[sp,#32]
 str x9,[x24,#8]
 ldr w9,[sp,#16]
 str x9,[x24,#16]
 ldrh w9,[sp,#28]
 str w9,[x24,#24]
 ldr w9,[sp,#20]
 str w9,[x24,#28]
 ldr x9,[sp,#40]
 str x9,[x24,#48]
 mov x0,#0
 b .Lmetadata_return
.Lmetadata_statx_error:
 mov x19,x0
 adr x9,wjfa_statx_state
 ldrb w10,[x9]
 cmp w10,#1
 b.eq .Lmetadata_first_error
 mov x0,#0
 mov x1,#0
 mov x2,#0
 mov x3,#0xfff
 mov x4,#0
 mov x8,#291
 svc #0
 cmn x0,#14
 b.ne .Lmetadata_unavailable
 adr x9,wjfa_statx_state
 mov w10,#1
 strb w10,[x9]
.Lmetadata_first_error:
 mov x0,x19
 b .Lmetadata_return
.Lmetadata_unavailable:
 adr x9,wjfa_statx_state
 mov w10,#2
 strb w10,[x9]
.Lmetadata_fallback:
 cmp x23,#0x1000
 b.ne .Lmetadata_fstatat
 mov x0,x21
 mov x1,sp
 mov x8,#80
 svc #0
 b .Lmetadata_fallback_result
.Lmetadata_fstatat:
 mov x0,#-100
 mov x1,x22
 mov x2,sp
 mov x3,x23
 mov x8,#79
 svc #0
.Lmetadata_fallback_result:
 tbnz x0,#63,.Lmetadata_return
 ldr x9,[sp]
 str x9,[x24]
 ldr x9,[sp,#8]
 str x9,[x24,#8]
 ldr w9,[sp,#20]
 str x9,[x24,#16]
 ldr w9,[sp,#16]
 str w9,[x24,#24]
 ldr w9,[sp,#24]
 str w9,[x24,#28]
 ldr x9,[sp,#48]
 str x9,[x24,#48]
 mov x0,#0
.Lmetadata_return:
 RESTORE 272
.size wjfa_metadata,.-wjfa_metadata

/* Preserve the original debug File/OwnedFd destruction check: EBADF at
 * F_GETFD aborts; the subsequent single close return is ignored.
 */
.type wjfa_checked_close,%function
wjfa_checked_close:
 mov x9,x0
 mov x1,#1
 mov x8,#25
 svc #0
 cmn x0,#9
 b.eq wjfa_fatal
 mov x0,x9
 mov x8,#57
 svc #0
 ret
.size wjfa_checked_close,.-wjfa_checked_close

/* Restore the original SIGABRT disposition and unblock it before tgkill.
 * Exit134 is used only if the actual signal did not terminate the process.
 */
.type wjfa_fatal,%function
wjfa_fatal:
 sub sp,sp,#64
 stp xzr,xzr,[sp]
 stp xzr,xzr,[sp,#16]
 stp xzr,xzr,[sp,#32]
 stp xzr,xzr,[sp,#48]
 mov x0,#6
 mov x1,sp
 mov x2,#0
 mov x3,#8
 mov x8,#134
 svc #0
 mov x9,#32
 str x9,[sp,#40]
 mov x0,#1
 add x1,sp,#40
 mov x2,#0
 mov x3,#8
 mov x8,#135
 svc #0
 mov x8,#172
 svc #0
 mov x19,x0
 mov x8,#178
 svc #0
 mov x1,x0
 mov x0,x19
 mov x2,#6
 mov x8,#131
 svc #0
 mov x0,#134
 mov x8,#94
 svc #0
 brk #0
.size wjfa_fatal,.-wjfa_fatal
.Lempty_path:
 .byte 0
.balign 4
/* The file image constructor prepends232 bytes. This single byte begins
 * the separate4096-byte RW segment at complete image offset8192.
 */
/* Linux AArch64 ordinary Worker file protocol and buffered standard I/O.
 * The original seven callable file operations remain byte-for-byte intact.
 * This fragment starts in previously zero RX padding of that fixed image.
 * The 8192-byte BufReader and LineWriter transaction order match the
 * unchanged Rust journal-reference.rs observer; no host transport callbacks.
 */
.org 4096-IMAGE_HEADER_BYTES
.type wjfas_start,%function
wjfas_start:
 bl wjfas_ordinary_init
 mov x19,#0
 ldr x9,[sp]
 cmp x9,#1
 b.ne .Lstdio_protocol_failure
 sub sp,sp,#2,lsl #12
 sub sp,sp,#272
 add x20,sp,#256
 stp xzr,xzr,[x20]
.Lstdio_request:
 mov x0,x20
 mov x1,sp
 mov x2,#1
 bl wjfas_stdin_read
 cbz x0,.Lstdio_eof
 cmp x0,#1
 b.ne .Lstdio_protocol_failure
 add x1,sp,#1
 mov x2,#31
 bl wjfas_read_exact
 cmp x0,#1
 b.ne .Lstdio_protocol_failure
 mov x9,#-1
 str x9,[sp,#48]
 ldr x9,[sp]
 cmp x9,#1
 b.eq .Lstdio_open
 cmp x9,#7
 b.eq .Lstdio_named_path
 ldr x10,[sp,#16]
 cbnz x10,.Lstdio_protocol_failure
 ldr x10,[sp,#24]
 cbnz x10,.Lstdio_protocol_failure
 cbz x19,.Lstdio_protocol_failure
 mov x0,x19
 ldr x1,[sp,#8]
 cmp x9,#2
 b.eq .Lstdio_try
 cmp x9,#3
 b.eq .Lstdio_lock
 cbnz x1,.Lstdio_protocol_failure
 cmp x9,#4
 b.eq .Lstdio_check
 cmp x9,#5
 b.eq .Lstdio_snapshot
 cmp x9,#6
 b.eq .Lstdio_release
 b .Lstdio_protocol_failure
.Lstdio_open:
 cbnz x19,.Lstdio_protocol_failure
 ldr x9,[sp,#8]
 cmp x9,#1
 b.hi .Lstdio_protocol_failure
 ldr x9,[sp,#16]
 cmp x9,#1
 b.hi .Lstdio_protocol_failure
 b .Lstdio_path_read
.Lstdio_named_path:
 cbz x19,.Lstdio_protocol_failure
 ldr x9,[sp,#8]
 cbnz x9,.Lstdio_protocol_failure
 ldr x9,[sp,#16]
 cbnz x9,.Lstdio_protocol_failure
.Lstdio_path_read:
 ldr x22,[sp,#24]
 adds x23,x22,#1
 b.cs .Lstdio_execution_failure
 tbnz x23,#63,.Lstdio_execution_failure
 mov x0,#0
 mov x1,x23
 mov x2,#3
 mov x3,#0x22
 mov x4,#-1
 mov x5,#0
 mov x8,#222
 svc #0
 cmn x0,#4095
 b.cs .Lstdio_execution_failure
 mov x21,x0
 mov x1,x21
 mov x2,x22
 bl wjfas_read_exact
 cmp x0,#1
 b.ne .Lstdio_protocol_failure
 ldr x9,[sp]
 cmp x9,#7
 b.eq .Lstdio_named_call
 mov x0,x21
 mov x1,x22
 ldr x2,[sp,#8]
 ldr x3,[sp,#16]
 add x4,sp,#192
 bl wjfa_open
 mov x24,x0
 cbnz x0,.Lstdio_path_release
 ldr x19,[sp,#192]
 b .Lstdio_path_release
.Lstdio_named_call:
 mov x0,x19
 mov x1,x21
 mov x2,x22
 bl wjfa_check_named_at
 mov x24,x0
.Lstdio_path_release:
 mov x0,x21
 mov x1,x23
 mov x8,#215
 svc #0
 cbnz x0,.Lstdio_execution_failure
 mov x0,x24
 b .Lstdio_publish
.Lstdio_try:
 cmp x1,#1
 b.hi .Lstdio_protocol_failure
 add x2,sp,#48
 bl wjfa_try_lock
 b .Lstdio_publish
.Lstdio_lock:
 cmp x1,#1
 b.hi .Lstdio_protocol_failure
 bl wjfa_lock_for_io
 b .Lstdio_publish
.Lstdio_check:
 bl wjfa_check_named
 b .Lstdio_publish
.Lstdio_snapshot:
 mov x0,#0
 b .Lstdio_publish
.Lstdio_release:
 bl wjfa_release
 cbnz x0,.Lstdio_publish
 mov x19,#0
.Lstdio_publish:
 str x0,[sp,#40]
 IMM x9,0x3130454c49464a57
 str x9,[sp,#32]
 str xzr,[sp,#56]
 add x9,sp,#64
 mov x10,#16
.Lstdio_clear_snapshot:
 str xzr,[x9],#8
 subs x10,x10,#1
 b.ne .Lstdio_clear_snapshot
 cbz x19,.Lstdio_write
 mov x9,#1
 str x9,[sp,#56]
 mov x0,x19
 add x1,sp,#64
 bl wjfa_snapshot
 cbnz x0,.Lstdio_execution_failure
.Lstdio_write:
 add x0,sp,#32
 mov x1,#160
 bl wjfas_stdout_write
 cbnz x0,.Lstdio_execution_failure
 b .Lstdio_request
.Lstdio_eof:
 mov x0,#0
 b .Lstdio_cleanup_exit
.Lstdio_protocol_failure:
 mov x0,#64
 b .Lstdio_cleanup_exit
.Lstdio_execution_failure:
 mov x0,#71
.Lstdio_cleanup_exit:
 mov x25,x0
 cbz x19,.Lstdio_cleanup_done
 mov x0,x19
 bl wjfa_release
 cbz x0,.Lstdio_cleanup_done
 mov x25,#71
.Lstdio_cleanup_done:
 mov x0,x25
 mov x8,#94
 svc #0
 brk #0
.size wjfas_start,.-wjfas_start

/* Internal read_exact: x20 is this process's buffered state, x1/x2 are
 * destination/length. Return1 exact,0 untouched EOF,2 partial EOF,3 I/O error.
 * Retry EINTR here only; the first logical header byte calls read directly.
 */
.type wjfas_read_exact,%function
wjfas_read_exact:
 SAVE 0
 mov x21,x1
 mov x22,x2
 mov x23,x2
.Lstdio_exact_more:
 cbz x22,.Lstdio_exact_done
 mov x0,x20
 mov x1,x21
 mov x2,x22
 bl wjfas_stdin_read
 cmn x0,#4
 b.eq .Lstdio_exact_more
 tbnz x0,#63,.Lstdio_exact_error
 cbz x0,.Lstdio_exact_eof
 add x21,x21,x0
 sub x22,x22,x0
 b .Lstdio_exact_more
.Lstdio_exact_eof:
 mov x0,#0
 cmp x22,x23
 b.eq .Lstdio_exact_return
 mov x0,#2
 b .Lstdio_exact_return
.Lstdio_exact_error:
 mov x0,#3
 b .Lstdio_exact_return
.Lstdio_exact_done:
 mov x0,#1
.Lstdio_exact_return:
 RESTORE 0
.size wjfas_read_exact,.-wjfas_read_exact

/* AAPCS64 state,destination,requested bytes. State is exactly
 * {u64 pos,u64 filled,u8 data[8192]}; caller owns disjoint writable extents.
 * The Linux syscall does not alter x9..x17. EBADF becomes EOF. */
.type wjfas_stdin_read,%function
wjfas_stdin_read:
 mov x9,x0
 mov x10,x1
 mov x11,x2
 ldp x12,x13,[x9]
 cmp x12,x13
 b.lo .Lstdio_stdin_copy
 stp xzr,xzr,[x9]
 cmp x2,#2,lsl #12
 b.hs .Lstdio_stdin_direct
 mov x0,#0
 add x1,x9,#16
 mov x2,#8192
 mov x8,#63
 svc #0
 cmn x0,#9
 b.eq .Lstdio_stdin_eof
 tbnz x0,#63,.Lstdio_stdin_return
 str x0,[x9,#8]
 mov x13,x0
 mov x12,#0
.Lstdio_stdin_copy:
 sub x13,x13,x12
 cmp x13,x11
 csel x13,x13,x11,lo
 add x14,x9,#16
 add x14,x14,x12
 mov x15,#0
.Lstdio_stdin_copy_byte:
 cmp x15,x13
 b.hs .Lstdio_stdin_copy_done
 ldrb w16,[x14,x15]
 strb w16,[x10,x15]
 add x15,x15,#1
 b .Lstdio_stdin_copy_byte
.Lstdio_stdin_copy_done:
 add x12,x12,x13
 str x12,[x9]
 mov x0,x13
 ret
.Lstdio_stdin_direct:
 mov x0,#0
 mov x1,x10
 mov x2,x11
 mov x8,#63
 svc #0
 cmn x0,#9
 b.ne .Lstdio_stdin_return
.Lstdio_stdin_eof:
 mov x0,#0
.Lstdio_stdin_return:
 ret
.size wjfas_stdin_read,.-wjfas_stdin_read

/* AAPCS64 pointer,length. An empty LineWriter transaction writes through
 * its last LF before its remaining suffix. EINTR retries; raw EBADF means
 * successful discarded output for that actual write_all transaction only. */
.type wjfas_stdout_write,%function
wjfas_stdout_write:
 SAVE 0
 mov x19,x0
 mov x20,x1
 mov x21,#0
 mov x9,#0
.Lstdio_stdout_scan:
 cmp x9,x20
 b.hs .Lstdio_stdout_prefix
 ldrb w10,[x19,x9]
 cmp w10,#10
 b.ne .Lstdio_stdout_scan_next
 add x21,x9,#1
.Lstdio_stdout_scan_next:
 add x9,x9,#1
 b .Lstdio_stdout_scan
.Lstdio_stdout_prefix:
 cbz x21,.Lstdio_stdout_suffix
 mov x1,x19
 mov x2,x21
 bl wjfas_stdout_exact
 cbnz x0,.Lstdio_stdout_return
 add x19,x19,x21
 sub x20,x20,x21
.Lstdio_stdout_suffix:
 mov x1,x19
 mov x2,x20
 bl wjfas_stdout_exact
.Lstdio_stdout_return:
 RESTORE 0
.size wjfas_stdout_write,.-wjfas_stdout_write
.type wjfas_stdout_exact,%function
wjfas_stdout_exact:
 cbz x2,.Lstdio_stdout_ok
 mov x0,#1
 mov x8,#64
 svc #0
 cmn x0,#4
 b.eq wjfas_stdout_exact
 cmn x0,#9
 b.eq .Lstdio_stdout_ok
 tbnz x0,#63,.Lstdio_stdout_exact_return
 cbz x0,.Lstdio_stdout_zero
 add x1,x1,x0
 sub x2,x2,x0
 b wjfas_stdout_exact
.Lstdio_stdout_zero:
 mov x0,#1
 ret
.Lstdio_stdout_ok:
 mov x0,#0
.Lstdio_stdout_exact_return:
 ret
.size wjfas_stdout_exact,.-wjfas_stdout_exact

/* Original ordinary startup only: reserve missing0/1/2 before opening an
 * owned journal and ignore SIGPIPE. Linux AArch64 poll uses ppoll with zero
 * timespec and no mask. Retry EINTR; EINVAL/EAGAIN/ENOMEM select F_GETFD.
 * No owner callable changes process-wide signal state. */
.type wjfas_ordinary_init,%function
wjfas_ordinary_init:
 SAVE 80
 mov x19,#-1
 str xzr,[sp]
 mov x9,#1
 str x9,[sp,#8]
 mov x9,#2
 str x9,[sp,#16]
 stp xzr,xzr,[sp,#32]
.Lstdio_poll:
 mov x0,sp
 mov x1,#3
 add x2,sp,#32
 mov x3,#0
 mov x4,#8
 mov x8,#73
 svc #0
 tbz x0,#63,.Lstdio_poll_scan
 cmn x0,#4
 b.eq .Lstdio_poll
 cmn x0,#22
 b.eq .Lstdio_fcntl_start
 cmn x0,#11
 b.eq .Lstdio_fcntl_start
 cmn x0,#12
 b.eq .Lstdio_fcntl_start
 b wjfa_fatal
.Lstdio_poll_scan:
 mov x20,#0
.Lstdio_poll_next:
 add x9,sp,#6
 add x9,x9,x20,lsl #3
 ldrh w10,[x9]
 tst w10,#0x20
 b.eq .Lstdio_poll_advance
 bl wjfas_open_null
.Lstdio_poll_advance:
 add x20,x20,#1
 cmp x20,#3
 b.lo .Lstdio_poll_next
 b .Lstdio_sigpipe
.Lstdio_fcntl_start:
 mov x20,#0
.Lstdio_fcntl_next:
 mov x0,x20
 mov x1,#1
 mov x8,#25
 svc #0
 cmn x0,#9
 b.ne .Lstdio_fcntl_advance
 bl wjfas_open_null
.Lstdio_fcntl_advance:
 add x20,x20,#1
 cmp x20,#3
 b.lo .Lstdio_fcntl_next
.Lstdio_sigpipe:
 mov x9,#1
 str x9,[sp]
 str xzr,[sp,#8]
 stp xzr,xzr,[sp,#16]
 mov x0,#13
 mov x1,sp
 mov x2,#0
 mov x3,#8
 mov x8,#134
 svc #0
 cbnz x0,wjfa_fatal
 mov x0,#0
 RESTORE 80
.size wjfas_ordinary_init,.-wjfas_ordinary_init
.type wjfas_open_null,%function
wjfas_open_null:
 cmn x19,#1
 b.eq .Lstdio_null_open
 mov x0,x19
 mov x8,#23
 svc #0
 tbz x0,#63,.Lstdio_null_return
.Lstdio_null_open:
 mov x0,#-100
 adr x1,.Lstdio_dev_null
 mov x2,#2
 mov x3,#0
 mov x8,#56
 svc #0
 tbnz x0,#63,wjfa_fatal
 mov x19,x0
.Lstdio_null_return:
 ret
.size wjfas_open_null,.-wjfas_open_null
.Lstdio_dev_null:
 .asciz "/dev/null"
.balign 4
wjfas_payload_end:

.org RX_BYTES-IMAGE_HEADER_BYTES
wjfa_statx_state:
 .byte 0
.section .note.GNU-stack,"",%progbits
