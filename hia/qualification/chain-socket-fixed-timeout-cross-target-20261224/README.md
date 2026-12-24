# Fixed Duration/None socket timeout cross-target execution

Bounded standalone evidence for the corrected R4 timeout owner, not the
selected absolute M04 deadline transport. The original exact HIA and
corrected Rust fixture are unchanged. Native Linux x86-64 and AArch64 QEMU
user mode executed all six original Rust differential tests, including
real IPv4/IPv6, option kind independence, clone/lifetime and read expiry,
valid kernel durations, raw errors, and exact typed zero-duration static
error representation. HIA's action4 selects no syscall; the original std
typed zero branch only materializes its private static error object.
No valid-duration fallback or raw invalid typed socket is introduced.

The separately guarded minimal AArch64 transport admits semantic54,
SOL_SOCKET1, SO_RCVTIMEO20/SO_SNDTIMEO21, signed nonnegative seconds,
microseconds 0..999999, socklen16; actual LP64 target C assertions bind
native syscall208 and timeval layout. It stores both fields in aligned
temporary live stack memory, executes exactly one setsockopt, and returns
the signed raw kernel result. Six independently executed wrongly shaped
AArch64 requests trap before any setsockopt (including wrong semantic,
level, option, negative seconds, invalid microseconds and length).

Each experimental target ran the unchanged corrected Rust one-call test;
the native x64 trace decodes exactly eight timeout timeval requests (each
original/selected read minimum, read None, write five seconds and write
None). QEMU reports eight actual numeric option/length16 calls, all
successful; QEMU does not decode the timeval pointer. The original typed
differential independently checks actual kernel getter behavior. Both
trace runs establish zero-duration no timeout syscall; real kernel EINTR
was not induced.

A new source-bound deterministic raw replay records all 16,380 original
natural errno transitions plus original conversion/result/malformed cases
and complete boundary length sweeps, 16,550 guarded records, 4,104,400
bytes. The same exact complete stream executed on the previous exact
stock Direct and E3 objects, on native x86-64 experimental LLVM and under
AArch64 QEMU. All raw bytes are identical. Four external ABI refusal
controls and readonly input are independently executed on Direct and
both experimental LLVM targets only, not on private E3 buffers.

The archive retains exact source, original test executables, replay and
external guard executables, actual objects/IR, safe receipts, exact
original caller and Rust std provenance, one common full identical raw
stream, option/trace summaries and scoped digests. Physical ARM has not
been executed, no ordinary consumer or production configuration changed,
and no stock cross-target gate or whole-chain native qualification is
asserted.
