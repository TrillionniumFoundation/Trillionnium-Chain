/* GNU/Linux AArch64 acquisition and the existing 64-byte clock ABI.
 * Exactly one libc clock_gettime call; all epoch/millisecond conversion stays
 * in the separately compiled original clock_millis.hepta program. */
.text
.p2align 2
.global trnm_worker_now_ms_v1
.type trnm_worker_now_ms_v1,%function
trnm_worker_now_ms_v1:
 cbz x0,.Lclock_bad_abi
 stp x29,x30,[sp,#-64]!
 mov x29,sp
 str x19,[sp,#16]
 mov x19,x0
 stp xzr,xzr,[x19]
 stp xzr,xzr,[x19,#16]
 stp xzr,xzr,[x19,#32]
 stp xzr,xzr,[x19,#48]
 movz x9,#0x5757
 movk x9,#0x4c43,lsl #16
 movk x9,#0x524b,lsl #32
 movk x9,#0x3130,lsl #48
 str x9,[x19]
 mov x9,#1
 str x9,[x19,#8]
 stp xzr,xzr,[sp,#32]
 mov w0,wzr
 add x1,sp,#32
 bl clock_gettime
 cbnz w0,.Lclock_os_error
 ldp x9,x10,[sp,#32]
 str x9,[x19,#24]
 str x10,[x19,#32]
 mov x9,#2
 str x9,[x19,#8]
 add x0,sp,#32
 mov x1,#16
 add x2,sp,#48
 mov x3,#16
 add x4,sp,#32
 mov x5,xzr
 bl wnow_millis_hia
 str x0,[x19,#56]
 cbnz x0,.Lclock_conversion_error
 ldp x9,x10,[sp,#48]
 str x9,[x19,#40]
 str x10,[x19,#48]
 mov x9,#3
 str x9,[x19,#8]
 mov x0,xzr
 b .Lclock_return
.Lclock_os_error:
 bl __errno_location
 ldr w0,[x0]
 mov x9,#6
 lsl x9,x9,#32
 orr x0,x0,x9
 b .Lclock_return
.Lclock_conversion_error:
 mov x0,#1
 movk x0,#7,lsl #32
.Lclock_return:
 str x0,[x19,#16]
 ldr x19,[sp,#16]
 ldp x29,x30,[sp],#64
 ret
.Lclock_bad_abi:
 mov x0,#1
 movk x0,#4,lsl #32
 ret
.size trnm_worker_now_ms_v1,.-trnm_worker_now_ms_v1
.section .note.GNU-stack,"",%progbits
