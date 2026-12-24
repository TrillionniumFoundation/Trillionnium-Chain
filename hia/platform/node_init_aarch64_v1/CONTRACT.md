# Native AArch64 Node initialization I/O and cleanup

This target profile retains the existing HIA NIS1 I/O transition, marker
encoder, and NCL1 cleanup transition. The Linux transports translate their
existing syscall tags into the native AArch64 ABI. HIA continues to decide
progress, retries, EOF, error precedence, completion and descriptor cleanup.

The I/O transport maps protocol read/write/fsync tags 0/1/74 to native
syscalls 63/64/82. It borrows the original file descriptor and data span.
It preserves the shared file-description offset, performs no seek or close,
and publishes a read count only after HIA returns terminal success. An empty
write still requests fsync. EINTR behavior and full-width error envelopes
remain in the original HIA transition.

The cleanup transport maps unlink/openat/fsync/close tags 87/257/74/3 to
unlinkat/openat/fsync/close 35/56/82/57. Unlink uses AT_FDCWD and flags zero.
All pathname offsets and ordering come from NCL1. Marker removal precedes
directory pathname validation; open and fsync retries and ignored close
errors remain HIA decisions. The original partial filesystem effects remain.

Cleanup uses an explicitly separate synchronous borrowed Rust-slice entry,
with six ABI words and a Core result slot. It checks isize extents, nonempty
null pointers, address wrap, and pairwise aliasing. Empty and adjacent ranges
retain their original semantics. Live allocation ownership and exclusive
mutable borrows remain caller obligations. This entry does not introduce
the retained upstream f0 wrapper's 1 MiB limit into pathname behavior.
The original upstream wrapper and its machine bytes remain in the object.

The two target-specific Rust modules differ from their original bridges only
in the architecture guard and corresponding error string. Their ownership,
framing, integrity checks, status decoding and test bodies remain exact.
The native C header check verifies LP64, descriptor width, syscall numbers,
and original open flags against the actual Linux AArch64 headers.

Emission, transport compilation, standalone functional qualification and
ordinary Node/Cargo qualification are separate stages. Each final archive
must bind exact source identities, Core and emitted objects, complete linked
RX text, every CALL26 relocation, and original test rosters. Full Node and
whole-chain migration remain governed by their original integration gates.
