/* Linux AArch64 Ingress snapshot v3 owner.
 * Original same-read UTF-8 ownership and typed JSON diagnostic lifetimes.
 * The five business operations are the original compiled HIA functions.
 * Platform instructions own allocation, immutable publication and cleanup.
 */
.arch armv8-a
.text
.equ ABI_TAG,0x400000000
.equ ALLOC_TAG,0x500000000
.equ JSON_TAG,0x900000000
.equ UTF8_TAG,0x600000000
.equ BLOB_MAGIC,0x0031304452544a57
.equ ERROR_MAGIC,0x0033524553494a57
.equ ACK_MAGIC,0x3130524b43414a57
.equ INGRESS_MAGIC,0x313044474e494a57
.equ SNAPSHOT_MAGIC,0x0033304e53494a57
.equ DIAGNOSTIC_MAGIC,0x33304f4544494a57
.equ RAW_MAGIC,0x3330305741524a57
.equ wjt_reader_read_raw,wjt_reader_image+232
.equ wjt_reader_snapshot,wjt_reader_image+2792
.equ wjt_reader_view,wjt_reader_image+3048
.equ wjt_reader_release,wjt_reader_image+3560
.hidden wjt_plan
.hidden wjt_ack
.hidden wjt_ingress
.hidden wjt_digest
.hidden wjt_capture
.macro IMM reg,value
 movz \reg,#((\value)&0xffff)
 movk \reg,#(((\value)>>16)&0xffff),lsl #16
 movk \reg,#(((\value)>>32)&0xffff),lsl #32
 movk \reg,#(((\value)>>48)&0xffff),lsl #48
.endm
/* Slots use the original 2048-byte private-frame coordinates. */
.macro LOAD reg,slot
 ldr \reg,[sp,#(2048-\slot)]
.endm
.macro STORE reg,slot
 str \reg,[sp,#(2048-\slot)]
.endm
.macro ADDRESS reg,slot
 add \reg,sp,#(2048-\slot)
.endm
.macro CHECK_OWNER magic
 cbz x0,wjt_bad_owner
 ldr x9,[x0]
 IMM x10,\magic
 cmp x9,x10
 b.ne wjt_bad_owner
.endm

.globl trnm_worker_journal_ingress_snapshot_read_v3
.type trnm_worker_journal_ingress_snapshot_read_v3,%function
trnm_worker_journal_ingress_snapshot_read_v3:
 cbz x5,wjt_bad_argument
 cbz x4,wjt_bad_argument
 cbz x2,wjt_bad_argument
 cbz x3,wjt_bad_argument
 tbnz x1,#63,wjt_bad_argument
 cbnz x0,wjt_read
 cbnz x1,wjt_bad_argument
 b wjt_read
.size trnm_worker_journal_ingress_snapshot_read_v3,.-trnm_worker_journal_ingress_snapshot_read_v3

.type wjt_read,%function
wjt_read:
 stp x29,x30,[sp,#-16]!
 mov x29,sp
 sub sp,sp,#2048
 STORE x19,8
 STORE x20,16
 STORE x21,24
 STORE x22,32
 STORE x23,40
 STORE x4,2000
 STORE xzr,2008
 STORE xzr,2016
 STORE x5,2024
 STORE xzr,2032
 STORE x2,48
 STORE x3,56
 mov x9,#2
 STORE x9,64
 STORE x0,216
 STORE x1,224
 STORE xzr,72
 STORE xzr,80
 STORE xzr,88
 STORE xzr,96
 STORE xzr,112
 STORE xzr,128
 STORE xzr,144
 STORE xzr,200
 mov x9,x3
 mov x10,#20
.Lzero_error:
 stp xzr,xzr,[x9],#16
 subs x10,x10,#1
 b.ne .Lzero_error
 LOAD x10,56
 IMM x9,ERROR_MAGIC
 str x9,[x10]
 mov x9,#2
 str x9,[x10,#8]
 IMM x9,INGRESS_MAGIC
 STORE x9,232
 LOAD x0,216
 LOAD x1,224
 ADDRESS x2,72
 LOAD x3,56
 add x3,x3,#48
 bl wjt_reader_read_raw
 cbnz x0,wjt_reader_failure
 LOAD x0,72
 ADDRESS x1,448
 bl wjt_reader_snapshot
 cbnz x0,wjt_component_failure
 LOAD x0,72
 ADDRESS x1,80
 ADDRESS x2,88
 bl wjt_reader_view
 cbnz x0,wjt_component_failure
 LOAD x9,416
 IMM x10,100000
 cmp x9,x10
 b.hi wjt_component_failure
 STORE x9,160
 mov x10,#24
 mul x9,x9,x10
 add x9,x9,#64
 STORE x9,104
 mov x0,x9
 bl wjt_allocate
 cmn x0,#4095
 b.cs wjt_allocation_failure
 STORE x0,96
 mov x2,x0
 LOAD x0,80
 LOAD x1,88
 LOAD x3,104
 ADDRESS x4,512
 mov x5,#64
 bl wjt_plan
 cbnz x0,wjt_component_failure
 LOAD x19,96
 IMM x9,0x3153454e494c4a57
 ldr x10,[x19]
 cmp x10,x9
 b.ne wjt_component_failure
 LOAD x9,160
 ldr x10,[x19,#8]
 cmp x10,x9
 b.ne wjt_component_failure
 LOAD x9,88
 ldr x10,[x19,#24]
 cmp x10,x9
 b.ne wjt_component_failure
 LOAD x9,104
 ldr x10,[x19,#40]
 cmp x10,x9
 b.ne wjt_component_failure
 ldr x9,[x19,#16]
 LOAD x10,88
 cmp x9,x10
 b.hi wjt_component_failure
 STORE x9,168
 add x9,x9,#2048
 STORE x9,208
 ldr x9,[x19,#32]
 STORE x9,176
 LOAD x9,160
 cbz x9,wjt_owner_allocate
 LOAD x0,208
 STORE x0,120
 bl wjt_allocate
 cmn x0,#4095
 b.cs wjt_allocation_failure
 STORE x0,112
 LOAD x0,208
 STORE x0,136
 bl wjt_allocate
 cmn x0,#4095
 b.cs wjt_allocation_failure
 STORE x0,128
wjt_owner_allocate:
 LOAD x9,160
 mov x10,#40
 mul x9,x9,x10
 add x9,x9,#160
 STORE x9,192
 LOAD x10,160
 cbz x10,wjt_owner_round
 mov x11,#2055
 mul x10,x10,x11
 adds x9,x9,x10
 b.cs wjt_component_failure
 LOAD x10,88
 adds x9,x9,x10
 b.cs wjt_component_failure
wjt_owner_round:
 adds x9,x9,#40
 b.cs wjt_component_failure
 adds x9,x9,#4095
 b.cs wjt_component_failure
 and x9,x9,#-4096
 STORE x9,152
 mov x0,x9
 bl wjt_allocate
 cmn x0,#4095
 b.cs wjt_allocation_failure
 STORE x0,144
 STORE xzr,184
wjt_next_record:
 LOAD x9,184
 LOAD x10,160
 cmp x9,x10
 b.eq wjt_all_records_decoded
 mov x10,#24
 mul x9,x9,x10
 LOAD x19,96
 add x19,x19,x9
 add x19,x19,#64
 ldr x9,[x19]
 STORE x9,240
 ldr x10,[x19,#8]
 STORE x10,248
 adds x9,x9,x10
 b.cs wjt_component_failure
 LOAD x11,88
 cmp x9,x11
 b.hi wjt_component_failure
 LOAD x11,168
 cmp x10,x11
 b.hi wjt_component_failure
 ldr x9,[x19,#16]
 cbz x9,wjt_component_failure
 LOAD x10,176
 cmp x9,x10
 b.hi wjt_component_failure
 STORE x9,256
 LOAD x0,80
 LOAD x9,240
 add x0,x0,x9
 LOAD x1,248
 LOAD x2,128
 LOAD x3,208
 LOAD x4,112
 LOAD x5,208
 LOAD x9,64
 cmp x9,#1
 b.ne wjt_call_ingress
 bl wjt_ack
 b wjt_decoded
wjt_call_ingress:
 bl wjt_ingress
wjt_decoded:
 lsr x9,x0,#32
 cbnz x9,wjt_component_failure
 cmp w0,#100
 b.eq wjt_component_failure
 STORE x0,264
 LOAD x19,128
 ldr x9,[x19,#40]
 cmp x9,x0
 b.ne wjt_component_failure
 LOAD x9,232
 ldr x10,[x19]
 cmp x10,x9
 b.ne wjt_component_failure
 ldr x9,[x19,#8]
 cmp x9,#256
 b.lo wjt_component_failure
 LOAD x10,208
 cmp x9,x10
 b.hi wjt_component_failure
 LOAD x10,248
 add x10,x10,#2048
 cmp x9,x10
 b.hi wjt_component_failure
 LOAD x10,264
 cbnz x10,wjt_typed_failure
 STORE x9,272
 LOAD x10,192
 add x10,x10,#7
 and x10,x10,#-8
 adds x11,x10,x9
 b.cs wjt_component_failure
 LOAD x12,152
 cmp x11,x12
 b.hi wjt_component_failure
 STORE x11,192
 mov x20,x10
 LOAD x19,144
 LOAD x9,184
 mov x10,#40
 mul x9,x9,x10
 add x0,x19,x9
 add x0,x0,#160
 LOAD x9,256
 str x9,[x0]
 LOAD x9,240
 str x9,[x0,#8]
 LOAD x9,248
 str x9,[x0,#16]
 str x20,[x0,#24]
 LOAD x9,272
 str x9,[x0,#32]
 add x0,x19,x20
 LOAD x1,128
 LOAD x2,272
 bl wjt_copy
 LOAD x9,184
 add x9,x9,#1
 STORE x9,184
 b wjt_next_record

wjt_all_records_decoded:
 ADDRESS x9,704
 stp xzr,xzr,[x9]
 stp xzr,xzr,[x9,#16]
 stp xzr,xzr,[x9,#32]
 stp xzr,xzr,[x9,#48]
 LOAD x0,80
 LOAD x1,88
 ADDRESS x2,704
 mov x3,#64
 ADDRESS x4,1920
 mov x5,#1208
 bl wjt_digest
 cmp x0,#1
 b.hi wjt_component_failure
 LOAD x0,144
 LOAD x9,192
 add x0,x0,x9
 ADDRESS x1,672
 mov x2,#32
 bl wjt_copy
 IMM x9,SNAPSHOT_MAGIC
 str x9,[x0]
 LOAD x19,144
 IMM x9,BLOB_MAGIC
 str x9,[x19]
 LOAD x9,192
 str x9,[x19,#8]
 LOAD x9,64
 str x9,[x19,#16]
 LOAD x9,160
 str x9,[x19,#24]
 mov x10,#40
 mul x10,x9,x10
 add x10,x10,#160
 str x10,[x19,#64]
 LOAD x9,88
 str x9,[x19,#32]
 LOAD x9,176
 str x9,[x19,#40]
 mov x9,#160
 str x9,[x19,#48]
 mov x9,#40
 str x9,[x19,#56]
 mov x9,#256
 str x9,[x19,#72]
 IMM x9,67108864
 str x9,[x19,#80]
 IMM x9,100000
 str x9,[x19,#88]
 mov x9,#1
 str x9,[x19,#96]
 LOAD x9,152
 str x9,[x19,#104]
 LOAD x9,408
 str x9,[x19,#112]
 LOAD x9,392
 str x9,[x19,#120]
 LOAD x9,384
 str x9,[x19,#128]
 b wjt_cleanup

wjt_reader_failure:
 STORE x0,200
 LOAD x10,56
 mov x9,#1
 str x9,[x10,#16]
 IMM x10,UTF8_TAG
 cmp x0,x10
 b.ne wjt_cleanup
 LOAD x9,72
 cbz x9,wjt_component_failure
 STORE x9,2032
 STORE xzr,72
 b wjt_cleanup
wjt_typed_failure:
 ldr x9,[x19,#8]
 cmp x9,#256
 b.ne wjt_component_failure
 LOAD x10,56
 mov x9,#2
 str x9,[x10,#16]
 LOAD x9,256
 str x9,[x10,#24]
 LOAD x9,240
 str x9,[x10,#32]
 LOAD x9,248
 str x9,[x10,#40]
 add x0,x10,#64
 mov x1,x19
 mov x2,#256
 bl wjt_copy
 LOAD x9,248
 adds x9,x9,#352
 b.cs wjt_component_failure
 adds x9,x9,#4095
 b.cs wjt_component_failure
 and x9,x9,#-4096
 STORE x9,2016
 mov x0,x9
 bl wjt_allocate
 cmn x0,#4095
 b.cs wjt_allocation_failure
 STORE x0,2008
 add x2,x0,#64
 LOAD x0,128
 LOAD x1,208
 LOAD x3,2016
 sub x3,x3,#64
 LOAD x4,112
 LOAD x5,208
 bl wjt_capture
 cbnz x0,wjt_component_failure
 LOAD x19,2008
 IMM x9,DIAGNOSTIC_MAGIC
 str x9,[x19]
 LOAD x9,2016
 str x9,[x19,#8]
 ldr x9,[x19,#72]
 str x9,[x19,#16]
 str xzr,[x19,#24]
 LOAD x9,256
 str x9,[x19,#32]
 LOAD x9,240
 str x9,[x19,#40]
 LOAD x9,248
 str x9,[x19,#48]
 LOAD x9,88
 str x9,[x19,#56]
 mov x0,x19
 LOAD x1,2016
 mov x2,#1
 mov x8,#226
 svc #0
 cmn x0,#4095
 b.cs wjt_allocation_failure
 IMM x9,JSON_TAG
 LOAD x10,264
 orr x9,x9,x10
 STORE x9,200
 b wjt_cleanup
wjt_allocation_failure:
 neg x0,x0
 IMM x9,ALLOC_TAG
 orr x0,x0,x9
 b wjt_private_failure
wjt_component_failure:
 IMM x0,ABI_TAG+4
wjt_private_failure:
 STORE x0,200
 LOAD x10,56
 mov x9,#3
 str x9,[x10,#16]
wjt_cleanup:
 LOAD x0,96
 cbz x0,wjt_cleanup_scratch
 LOAD x1,104
 mov x8,#215
 svc #0
 cbnz x0,wjt_cleanup_abort
wjt_cleanup_scratch:
 LOAD x0,112
 cbz x0,wjt_cleanup_output
 LOAD x1,120
 mov x8,#215
 svc #0
 cbnz x0,wjt_cleanup_abort
wjt_cleanup_output:
 LOAD x0,128
 cbz x0,wjt_cleanup_raw
 LOAD x1,136
 mov x8,#215
 svc #0
 cbnz x0,wjt_cleanup_abort
wjt_cleanup_raw:
 LOAD x0,72
 cbz x0,wjt_cleanup_complete
 bl wjt_reader_release
 cbnz x0,wjt_cleanup_abort
wjt_cleanup_complete:
 LOAD x9,200
 cbnz x9,wjt_unpublish
 LOAD x0,144
 LOAD x1,152
 mov x2,#1
 mov x8,#226
 svc #0
 cmn x0,#4095
 b.cs wjt_protection_failure
 LOAD x10,48
 LOAD x9,144
 str x9,[x10]
 b wjt_return
wjt_protection_failure:
 neg x0,x0
 IMM x9,ALLOC_TAG
 orr x0,x0,x9
 STORE x0,200
 LOAD x10,56
 mov x9,#3
 str x9,[x10,#16]
wjt_unpublish:
 LOAD x0,144
 cbz x0,wjt_return
 LOAD x1,152
 mov x8,#215
 svc #0
 cbnz x0,wjt_cleanup_abort
wjt_return:
 LOAD x0,2032
 cbz x0,wjt_return_json_diagnostic
 IMM x9,UTF8_TAG
 LOAD x10,200
 cmp x10,x9
 b.ne wjt_discard_utf8
 LOAD x10,2024
 str x0,[x10]
 b wjt_return_json_diagnostic
wjt_discard_utf8:
 bl wjt_reader_release
 cbnz x0,wjt_cleanup_abort
wjt_return_json_diagnostic:
 LOAD x0,2008
 cbz x0,wjt_return_result
 LOAD x9,200
 lsr x9,x9,#32
 cmp w9,#9
 b.ne wjt_discard_diagnostic
 LOAD x10,2000
 str x0,[x10]
 b wjt_return_result
wjt_discard_diagnostic:
 LOAD x1,2016
 mov x8,#215
 svc #0
 cbnz x0,wjt_cleanup_abort
wjt_return_result:
 LOAD x0,200
 LOAD x19,8
 LOAD x20,16
 LOAD x21,24
 LOAD x22,32
 LOAD x23,40
 add sp,sp,#2048
 ldp x29,x30,[sp],#16
 ret
wjt_cleanup_abort:
 bl abort
 brk #0
.size wjt_read,.-wjt_read

.type wjt_allocate,%function
wjt_allocate:
 mov x1,x0
 mov x0,#0
 mov x2,#3
 mov x3,#0x22
 mov x4,#-1
 mov x5,#0
 mov x8,#222
 svc #0
 ret
.size wjt_allocate,.-wjt_allocate

/* Private copy returns the first byte after the destination extent. */
.type wjt_copy,%function
wjt_copy:
 cbz x2,.Lcopy_done
.Lcopy_loop:
 ldrb w9,[x1],#1
 strb w9,[x0],#1
 subs x2,x2,#1
 b.ne .Lcopy_loop
.Lcopy_done:
 ret
.size wjt_copy,.-wjt_copy

.globl trnm_worker_journal_ingress_snapshot_view_v3
.type trnm_worker_journal_ingress_snapshot_view_v3,%function
trnm_worker_journal_ingress_snapshot_view_v3:
 cbz x1,wjt_bad_argument
 cbz x2,wjt_bad_argument
 CHECK_OWNER BLOB_MAGIC
 ldr x9,[x0,#8]
 str x0,[x1]
 str x9,[x2]
 mov x0,#0
 ret
.size trnm_worker_journal_ingress_snapshot_view_v3,.-trnm_worker_journal_ingress_snapshot_view_v3

.globl trnm_worker_journal_ingress_snapshot_metadata_v3
.type trnm_worker_journal_ingress_snapshot_metadata_v3,%function
trnm_worker_journal_ingress_snapshot_metadata_v3:
 cbz x1,wjt_bad_argument
 CHECK_OWNER BLOB_MAGIC
 mov x9,x0
 mov x10,x1
 mov x11,#10
.Lmetadata_copy:
 ldp x12,x13,[x9],#16
 stp x12,x13,[x10],#16
 subs x11,x11,#1
 b.ne .Lmetadata_copy
 mov x0,#0
 ret
.size trnm_worker_journal_ingress_snapshot_metadata_v3,.-trnm_worker_journal_ingress_snapshot_metadata_v3

.globl trnm_worker_journal_ingress_snapshot_record_v3
.type trnm_worker_journal_ingress_snapshot_record_v3,%function
trnm_worker_journal_ingress_snapshot_record_v3:
 cbz x2,wjt_bad_argument
 CHECK_OWNER BLOB_MAGIC
 ldr x9,[x0,#24]
 cmp x1,x9
 b.hs wjt_record_range
 mov x9,#40
 mul x9,x1,x9
 add x10,x0,x9
 add x10,x10,#160
 ldr x9,[x10,#24]
 add x9,x0,x9
 str x9,[x2]
 ldr x9,[x10,#32]
 str x9,[x2,#8]
 ldr x9,[x10]
 str x9,[x2,#16]
 ldr x9,[x10,#8]
 str x9,[x2,#24]
 ldr x9,[x10,#16]
 str x9,[x2,#32]
 mov x0,#0
 ret
.size trnm_worker_journal_ingress_snapshot_record_v3,.-trnm_worker_journal_ingress_snapshot_record_v3

.globl trnm_worker_journal_ingress_snapshot_release_v3
.type trnm_worker_journal_ingress_snapshot_release_v3,%function
trnm_worker_journal_ingress_snapshot_release_v3:
 CHECK_OWNER BLOB_MAGIC
 ldr x1,[x0,#104]
 mov x8,#215
 svc #0
 cmn x0,#4095
 b.cs wjt_release_error
 mov x0,#0
 ret
.size trnm_worker_journal_ingress_snapshot_release_v3,.-trnm_worker_journal_ingress_snapshot_release_v3
wjt_release_error:
 neg x0,x0
 IMM x9,ALLOC_TAG
 orr x0,x0,x9
 ret
wjt_bad_argument:
 IMM x0,ABI_TAG+1
 ret
wjt_bad_owner:
 IMM x0,ABI_TAG+2
 ret
wjt_record_range:
 IMM x0,ABI_TAG+3
 ret

/* The 32-byte digest tail is private to this same immutable snapshot. */
.globl trnm_worker_journal_ingress_snapshot_digest_v3
.type trnm_worker_journal_ingress_snapshot_digest_v3,%function
trnm_worker_journal_ingress_snapshot_digest_v3:
 cbz x1,wjt_bad_argument
 CHECK_OWNER BLOB_MAGIC
 ldr x9,[x0,#16]
 cmp x9,#2
 b.ne wjt_bad_owner
 ldr x9,[x0,#8]
 add x10,x0,x9
 IMM x9,SNAPSHOT_MAGIC
 ldr x11,[x10,#32]
 cmp x11,x9
 b.ne wjt_bad_owner
 ldp x9,x11,[x10]
 stp x9,x11,[x1]
 ldp x9,x11,[x10,#16]
 stp x9,x11,[x1,#16]
 mov x0,#0
 ret
.size trnm_worker_journal_ingress_snapshot_digest_v3,.-trnm_worker_journal_ingress_snapshot_digest_v3

.globl trnm_worker_journal_ingress_snapshot_diagnostic_view_v3
.type trnm_worker_journal_ingress_snapshot_diagnostic_view_v3,%function
trnm_worker_journal_ingress_snapshot_diagnostic_view_v3:
 cbz x1,wjt_bad_argument
 cbz x2,wjt_bad_argument
 CHECK_OWNER DIAGNOSTIC_MAGIC
 add x9,x0,#64
 str x9,[x1]
 ldr x9,[x0,#16]
 str x9,[x2]
 mov x0,#0
 ret
.size trnm_worker_journal_ingress_snapshot_diagnostic_view_v3,.-trnm_worker_journal_ingress_snapshot_diagnostic_view_v3

.globl trnm_worker_journal_ingress_snapshot_diagnostic_context_v3
.type trnm_worker_journal_ingress_snapshot_diagnostic_context_v3,%function
trnm_worker_journal_ingress_snapshot_diagnostic_context_v3:
 cbz x1,wjt_bad_argument
 CHECK_OWNER DIAGNOSTIC_MAGIC
 ldp x9,x10,[x0,#32]
 stp x9,x10,[x1]
 ldp x9,x10,[x0,#48]
 stp x9,x10,[x1,#16]
 mov x0,#0
 ret
.size trnm_worker_journal_ingress_snapshot_diagnostic_context_v3,.-trnm_worker_journal_ingress_snapshot_diagnostic_context_v3

.globl trnm_worker_journal_ingress_snapshot_diagnostic_release_v3
.type trnm_worker_journal_ingress_snapshot_diagnostic_release_v3,%function
trnm_worker_journal_ingress_snapshot_diagnostic_release_v3:
 CHECK_OWNER DIAGNOSTIC_MAGIC
 ldr x1,[x0,#8]
 mov x8,#215
 svc #0
 cmn x0,#4095
 b.cs wjt_release_error
 mov x0,#0
 ret
.size trnm_worker_journal_ingress_snapshot_diagnostic_release_v3,.-trnm_worker_journal_ingress_snapshot_diagnostic_release_v3

.macro CHECK_UTF8_OWNER
 CHECK_OWNER RAW_MAGIC
 IMM x9,UTF8_TAG
 ldr x10,[x0,#104]
 cmp x10,x9
 b.ne wjt_bad_owner
.endm

.globl trnm_worker_journal_ingress_snapshot_utf8_view_v3
.type trnm_worker_journal_ingress_snapshot_utf8_view_v3,%function
trnm_worker_journal_ingress_snapshot_utf8_view_v3:
 cbz x1,wjt_bad_argument
 cbz x2,wjt_bad_argument
 CHECK_UTF8_OWNER
 add x9,x0,#4096
 str x9,[x1]
 ldr x9,[x0,#24]
 str x9,[x2]
 mov x0,#0
 ret
.size trnm_worker_journal_ingress_snapshot_utf8_view_v3,.-trnm_worker_journal_ingress_snapshot_utf8_view_v3

.globl trnm_worker_journal_ingress_snapshot_utf8_context_v3
.type trnm_worker_journal_ingress_snapshot_utf8_context_v3,%function
trnm_worker_journal_ingress_snapshot_utf8_context_v3:
 cbz x1,wjt_bad_argument
 CHECK_UTF8_OWNER
 ldr x9,[x0,#24]
 str x9,[x1]
 ldr x9,[x0,#112]
 str x9,[x1,#8]
 ldr x9,[x0,#120]
 str x9,[x1,#16]
 ldr x9,[x0,#40]
 str x9,[x1,#24]
 ldr x9,[x0,#56]
 str x9,[x1,#32]
 ldr x9,[x0,#8]
 str x9,[x1,#40]
 mov x0,#0
 ret
.size trnm_worker_journal_ingress_snapshot_utf8_context_v3,.-trnm_worker_journal_ingress_snapshot_utf8_context_v3

.globl trnm_worker_journal_ingress_snapshot_utf8_release_v3
.type trnm_worker_journal_ingress_snapshot_utf8_release_v3,%function
trnm_worker_journal_ingress_snapshot_utf8_release_v3:
 CHECK_UTF8_OWNER
 b wjt_reader_release
.size trnm_worker_journal_ingress_snapshot_utf8_release_v3,.-trnm_worker_journal_ingress_snapshot_utf8_release_v3

.section .wjt_read_rx,"ax",%progbits
.balign 4096
wjt_reader_image:
.incbin "reader-image.rx"
.section .wjt_read_rw,"aw",%progbits
.balign 4096
.incbin "reader-image.rw"
.section .note.GNU-stack,"",%progbits
