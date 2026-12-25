/* Raw Path::parent. x0=remaining prefix bytes, x1=Some flag.
 * CurDir and ParentDir are valid removed components.
 */
.type wjl_parent_length,%function
wjl_parent_length:
 stp x29,x30,[sp,#-16]!
 cbz x1,wjl_parent_none
 mov x9,x0
 ldrb w12,[x9]
 cmp w12,#47
 cset x10,eq
 mov x11,x1
 bl wjl_trim_back
 cmp x11,x10
 b.ls wjl_parent_none
wjl_parent_find:
 cmp x11,x10
 b.ls wjl_parent_found
 sub x13,x11,#1
 ldrb w12,[x9,x13]
 cmp w12,#47
 b.eq wjl_parent_found
 sub x11,x11,#1
 b wjl_parent_find
wjl_parent_found:
 bl wjl_trim_back
 mov x0,x11
 mov x1,#1
 b wjl_parent_return
wjl_parent_none:
 mov x0,#0
 mov x1,#0
wjl_parent_return:
 ldp x29,x30,[sp],#16
 ret
.size wjl_parent_length,.-wjl_parent_length

/* Exact raw writer path parser. Four output words: leaf start, leaf length,
 * raw parent length, parent-empty flag. No writer operation is invoked.
 */
.type wjl_path_parts,%function
wjl_path_parts:
 WJL_SAVE 0
 mov x19,x0
 mov x20,x1
 mov x21,x2
 cbz x20,wjl_no_filename
 mov x9,x19
 ldrb w12,[x9]
 cmp w12,#47
 cset x10,eq
 mov x11,x20
 bl wjl_trim_back
 cmp x11,x10
 b.ls wjl_no_filename
 mov x22,x11
 mov x23,x11
wjl_find_start:
 cmp x23,x10
 b.ls wjl_found_start
 sub x13,x23,#1
 ldrb w12,[x9,x13]
 cmp w12,#47
 b.eq wjl_found_start
 sub x23,x23,#1
 b wjl_find_start
wjl_found_start:
 sub x24,x22,x23
 cmp x24,#1
 b.ne wjl_maybe_parent
 ldrb w12,[x9,x23]
 cmp w12,#46
 b.eq wjl_no_filename
 b wjl_path_named
wjl_maybe_parent:
 cmp x24,#2
 b.ne wjl_path_named
 ldrh w12,[x9,x23]
 mov w13,#0x2e2e
 cmp w12,w13
 b.eq wjl_no_filename
wjl_path_named:
 mov x11,x23
 bl wjl_trim_back
 stp x23,x24,[x21]
 cmp x11,#0
 cset x12,eq
 stp x11,x12,[x21,#16]
 mov x0,#1
 b wjl_parts_return
wjl_no_filename:
 mov x0,#0
wjl_parts_return:
 WJL_RESTORE 0
.size wjl_path_parts,.-wjl_path_parts

/* Private raw-component helper: x9 path, x10 root limit, x11 end;
 * x12/x13 scratch; preserves x14..x17 and all callee-saved registers.
 */
.type wjl_trim_back,%function
wjl_trim_back:
 cmp x11,x10
 b.ls wjl_trim_done
 sub x13,x11,#1
 ldrb w12,[x9,x13]
 cmp w12,#47
 b.eq wjl_trim_one
 cmp w12,#46
 b.ne wjl_trim_done
 cmp x11,#1
 b.eq wjl_trim_done
 sub x13,x11,#2
 ldrb w12,[x9,x13]
 cmp w12,#47
 b.ne wjl_trim_done
wjl_trim_one:
 sub x11,x11,#1
 b wjl_trim_back
wjl_trim_done:
 ret
.size wjl_trim_back,.-wjl_trim_back

/* Rust 1.95 DirBuilder::create_dir_all: two passes, actual mode 0777 mkdirat.
 * Only EEXIST consults following metadata; a false result preserves EEXIST.
 */
.type wjl_create_dirs,%function
wjl_create_dirs:
 WJL_SAVE 64
 mov x19,x0
 mov x20,x1
 mov x24,#0
 cbz x20,wjl_dirs_ok_unmapped
 bl wjl_parent_length
 cbz x1,wjl_dirs_ok_unmapped
 adds x26,x20,#1
 b.cs wjl_dirs_capacity
 tbnz x26,#63,wjl_dirs_capacity
 mov x0,#0
 mov x1,x26
 mov x2,#3
 mov x3,#0x22
 mov x4,#-1
 mov x5,#0
 mov x8,#222
 svc #0
 cmn x0,#4095
 b.cs wjl_dirs_alloc_errno_unmapped
 mov x21,x0
 mov x9,#0
wjl_dirs_copy:
 cmp x9,x20
 b.hs wjl_dirs_copied
 ldrb w10,[x19,x9]
 strb w10,[x21,x9]
 add x9,x9,#1
 b wjl_dirs_copy
wjl_dirs_copied:
 strb wzr,[x21,x20]
 mov x9,#0
wjl_dirs_scan:
 cmp x9,x20
 b.hs wjl_dirs_scanned
 ldrb w10,[x21,x9]
 cbz w10,wjl_dirs_nul
 add x9,x9,#1
 b wjl_dirs_scan
wjl_dirs_scanned:
 mov x23,#0
 mov x22,x20
wjl_dirs_descend:
 cbz x22,wjl_dirs_collect
 mov x0,x21
 mov x1,x22
 bl wjl_parent_length
 cbz x1,wjl_dirs_collect
 str x0,[sp]
 ldrb w9,[x21,x22]
 str x9,[sp,#8]
 strb wzr,[x21,x22]
 mov x0,#-100
 mov x1,x21
 mov x2,#0x1ff
 mov x8,#34
 svc #0
 tbz x0,#63,wjl_dirs_stop_descent
 cmn x0,#2
 b.eq wjl_dirs_missing
 cmn x0,#17
 b.ne wjl_dirs_io_error
 mov x0,x21
 bl wjl_is_dir_follow
 cbz x0,wjl_dirs_exists_error
wjl_dirs_stop_descent:
 ldr x9,[sp,#8]
 strb w9,[x21,x22]
 b wjl_dirs_collect
wjl_dirs_missing:
 add x23,x23,#1
 ldr x9,[sp,#8]
 strb w9,[x21,x22]
 ldr x22,[sp]
 b wjl_dirs_descend
wjl_dirs_collect:
 cbz x23,wjl_dirs_ok
 lsr x9,x23,#60
 cbnz x9,wjl_dirs_array_capacity
 lsl x1,x23,#3
 str x1,[sp,#16]
 mov x0,#0
 mov x2,#3
 mov x3,#0x22
 mov x4,#-1
 mov x5,#0
 mov x8,#222
 svc #0
 cmn x0,#4095
 b.cs wjl_dirs_alloc_errno
 mov x24,x0
 mov x22,x20
 mov x25,#0
wjl_dirs_record:
 str x22,[x24,x25,lsl #3]
 add x25,x25,#1
 cmp x25,x23
 b.hs wjl_dirs_ascend
 mov x0,x21
 mov x1,x22
 bl wjl_parent_length
 mov x22,x0
 b wjl_dirs_record
wjl_dirs_ascend:
 sub x25,x25,#1
 ldr x22,[x24,x25,lsl #3]
 ldrb w9,[x21,x22]
 str x9,[sp,#8]
 strb wzr,[x21,x22]
 mov x0,#-100
 mov x1,x21
 mov x2,#0x1ff
 mov x8,#34
 svc #0
 tbz x0,#63,wjl_dirs_ascended
 cmn x0,#17
 b.ne wjl_dirs_io_error
 mov x0,x21
 bl wjl_is_dir_follow
 cbz x0,wjl_dirs_exists_error
wjl_dirs_ascended:
 ldr x9,[sp,#8]
 strb w9,[x21,x22]
 cbnz x25,wjl_dirs_ascend
wjl_dirs_ok:
 mov x0,#0
 b wjl_dirs_free
wjl_dirs_nul:
 WJL_CONST x0,SEMANTICTAG+6
 b wjl_dirs_free
wjl_dirs_exists_error:
 mov x0,#-17
wjl_dirs_io_error:
 neg x0,x0
 WJL_CONST x9,STDIOTAG
 orr x0,x0,x9
 b wjl_dirs_free
wjl_dirs_array_capacity:
 mov x0,#-12
wjl_dirs_alloc_errno:
 neg x0,x0
 WJL_CONST x9,ALLOCTAG
 orr x0,x0,x9
wjl_dirs_free:
 mov x27,x0
 cbz x24,wjl_dirs_free_path
 mov x0,x24
 ldr x1,[sp,#16]
 mov x8,#215
 svc #0
wjl_dirs_free_path:
 mov x0,x21
 mov x1,x26
 mov x8,#215
 svc #0
 mov x0,x27
 b wjl_dirs_return
wjl_dirs_capacity:
 mov x0,#-12
wjl_dirs_alloc_errno_unmapped:
 neg x0,x0
 WJL_CONST x9,ALLOCTAG
 orr x0,x0,x9
 b wjl_dirs_return
wjl_dirs_ok_unmapped:
 mov x0,#0
wjl_dirs_return:
 WJL_RESTORE 64
.size wjl_create_dirs,.-wjl_create_dirs

/* Path::is_dir: follow symlinks and share the embedded File cache. The File
 * helper's symlink-metadata fallback remains unchanged in its own flag domain.
 */
.type wjl_is_dir_follow,%function
wjl_is_dir_follow:
 WJL_SAVE 256
 mov x19,x0
 adr x21,shared_statx_state
 ldrb w20,[x21]
 cmp w20,#2
 b.eq wjl_follow_fallback
 mov x9,sp
 mov x10,#16
wjl_follow_zero_statx:
 stp xzr,xzr,[x9],#16
 subs x10,x10,#1
 b.ne wjl_follow_zero_statx
 mov x0,#-100
 mov x1,x19
 mov x2,#0
 mov x3,#0xfff
 mov x4,sp
 mov x8,#291
 svc #0
 tbnz x0,#63,wjl_follow_statx_error
 cbnz w20,wjl_follow_statx_type
 mov w9,#1
 strb w9,[x21]
wjl_follow_statx_type:
 ldrh w0,[sp,#28]
 b wjl_follow_type
wjl_follow_statx_error:
 ldrb w9,[x21]
 cmp w9,#1
 b.eq wjl_follow_false
 mov x0,#0
 mov x1,#0
 mov x2,#0
 mov x3,#0xfff
 mov x4,#0
 mov x8,#291
 svc #0
 cmn x0,#14
 b.ne wjl_follow_unavailable
 mov w9,#1
 strb w9,[x21]
 b wjl_follow_false
wjl_follow_unavailable:
 mov w9,#2
 strb w9,[x21]
wjl_follow_fallback:
 mov x0,#-100
 mov x1,x19
 mov x2,sp
 mov x3,#0
 mov x8,#79
 svc #0
 tbnz x0,#63,wjl_follow_false
 ldr w0,[sp,#16]
wjl_follow_type:
 and w0,w0,#0xf000
 cmp w0,#0x4000
 cset x0,eq
 b wjl_follow_return
wjl_follow_false:
 mov x0,#0
wjl_follow_return:
 WJL_RESTORE 256
.size wjl_is_dir_follow,.-wjl_is_dir_follow
