/* Candidate ordinary framed transport. No business parsing is performed here.
 * Request32: command1, path_length, wire_length, reserved0; path, typed wire,
 * expected_digest32. Response96: WJRLPN1, status, diagnostic80.
 *
 * Distinct ELF entry avoids rewriting the frozen Writer object's own _start.
 * The final link MUST select wjr_normal_start explicitly. */
.globl wjr_normal_start
.hidden wjr_normal_start
.type wjr_normal_start,%function
wjr_normal_start:
 mov x29,#0
 mov x30,#0
 mov x5,x0
 ldr x1,[sp]
 add x2,sp,#8
 mov x6,sp
 mov x3,#0
 mov x4,#0
 WJR_ADDRESS x0,wjr_main
 bl __libc_start_main
 brk #0
.size wjr_normal_start,.-wjr_normal_start

/* Local buffer owner is [sp+256,sp+8464): 8208 bytes.
 * Protocol header is [0,32), response [32,128), diagnostic [48,128).
 * x19 path length, x20 wire length, x21 input owner, x22 map length,
 * x23 live map, w24 process result. All x19..x30 are restored on return. */
.type wjr_main,%function
wjr_main:
 WJR_SAVE WJR_NORMAL_LOCAL
 mov x19,x0
 bl wjr_file_init
 mov x22,#0
 mov x23,#0
 cmp x19,#1
 b.ne .Lwjr_normal_bad
 add x21,sp,#256
 stp xzr,xzr,[x21]

.Lwjr_normal_request:
 mov x0,x21
 mov x1,sp
 mov x2,#1
 bl wjr_file_stdin
 cbz x0,.Lwjr_normal_success
 cmp x0,#1
 b.ne .Lwjr_normal_bad
 add x1,sp,#1
 mov x2,#31
 bl wjr_normal_read_exact
 cmp w0,#1
 b.ne .Lwjr_normal_bad
 ldr x9,[sp]
 cmp x9,#1
 b.ne .Lwjr_normal_bad
 ldr x9,[sp,#24]
 cbnz x9,.Lwjr_normal_bad
 ldr x19,[sp,#8]
 ldr x20,[sp,#16]
 tbnz x19,#63,.Lwjr_normal_resource
 tbnz x20,#63,.Lwjr_normal_resource
 adds x22,x19,x20
 b.cs .Lwjr_normal_resource
 adds x22,x22,#33
 b.cs .Lwjr_normal_resource
 tbnz x22,#63,.Lwjr_normal_resource
 mov x0,#0
 mov x1,x22
 mov x2,#3
 mov x3,#0x22
 mov x4,#-1
 mov x5,#0
 mov x8,#222
 svc #0
 cmn x0,#4095
 b.cs .Lwjr_normal_resource
 mov x23,x0
 mov x1,x23
 sub x2,x22,#1
 bl wjr_normal_read_exact
 cmp w0,#1
 b.ne .Lwjr_normal_bad

 mov x0,x23
 mov x1,x19
 add x2,x23,x19
 mov x3,x20
 add x4,x2,x20
 add x5,sp,#48
 bl trnm_worker_journal_replace_v1
 str x0,[sp,#40]
 mov x0,x23
 mov x1,x22
 bl wjr_normal_unmap
 mov x23,#0
 cbnz w0,.Lwjr_normal_resource
 WJR_IMM x9,0x00314e504c524a57
 str x9,[sp,#32]
 add x0,sp,#32
 mov x1,#96
 bl wjr_file_stdout
 cbnz x0,.Lwjr_normal_resource
 b .Lwjr_normal_request

.Lwjr_normal_success:
 mov w24,#0
 b .Lwjr_normal_exit
.Lwjr_normal_bad:
 mov w24,#64
 b .Lwjr_normal_exit
.Lwjr_normal_resource:
 mov w24,#71
.Lwjr_normal_exit:
 mov x0,x23
 mov x1,x22
 bl wjr_normal_unmap
 mov x23,#0
 cbz w0,.Lwjr_normal_return
 mov w24,#71
.Lwjr_normal_return:
 mov w0,w24
 WJR_RESTORE WJR_NORMAL_LOCAL
.size wjr_main,.-wjr_main

/* x0 live map or zero, x1 mapped length; returns 0/1. The caller clears its
 * live-map register even on failure, matching the original no-second-unmap
 * behavior while this leaf itself preserves every callee-saved register. */
.type wjr_normal_unmap,%function
wjr_normal_unmap:
 cbz x0,.Lwjr_normal_unmap_ok
 mov x8,#215
 svc #0
 cmp x0,#0
 cset w0,ne
 ret
.Lwjr_normal_unmap_ok:
 mov w0,#0
 ret
.size wjr_normal_unmap,.-wjr_normal_unmap

/* Private input-owner context x21; x1 destination, x2 requested byte count.
 * Exactly the original read_exact retries EINTR. The request's first-byte
 * read deliberately keeps its original direct 0/1/other decision. */
.type wjr_normal_read_exact,%function
wjr_normal_read_exact:
 WJR_SAVE 0
 mov x25,x1
 mov x26,x2
.Lwjr_normal_read_more:
 cbz x26,.Lwjr_normal_read_ok
 mov x0,x21
 mov x1,x25
 mov x2,x26
 bl wjr_file_stdin
 cmn x0,#4
 b.eq .Lwjr_normal_read_more
 cmp x0,#0
 b.le .Lwjr_normal_read_bad
 add x25,x25,x0
 sub x26,x26,x0
 b .Lwjr_normal_read_more
.Lwjr_normal_read_ok:
 mov w0,#1
 b .Lwjr_normal_read_return
.Lwjr_normal_read_bad:
 mov w0,#0
.Lwjr_normal_read_return:
 WJR_RESTORE 0
.size wjr_normal_read_exact,.-wjr_normal_read_exact
