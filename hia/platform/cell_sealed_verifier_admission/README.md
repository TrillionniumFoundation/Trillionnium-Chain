# Original verifier metadata and seal precedence

This private test substitutes only the original pre-hash guard in the
archived verifier sibling. An inherited duplicate of the same file is
fixed fd 0; fixed fd 2 contains one closed 16-byte CSA1 request with the
original exact expected extent. The child performs fstat before deciding
regular-file, exact extent and low mode 0400. Only a passing file reaches
F_GET_SEALS, and all required bits must be present; extra seals are not
rejected. The original static error and real syscall errno are kept
separate. No path, fd selector, seek, alteration or payload read occurs.

Both pinned HIA compilers emit the same fixed 529-byte ELF, checked against
independently reconstructed reviewed assembly. The actual locked Rust test
runs old and native preflights on identical real descriptors. Cases include
normal and extra FUTURE_WRITE seals (both same digest), wrong extent, mode,
missing seals, and non-regular and ordinary nonsealable descriptors. An
actual absent input tests EBADF, not a fabricated syscall reply.

The existing complete real TCV2 test runs the preflight and already-qualified
native physical verifier pread in the matched-stock write, finalization,
digest, rewind and TCV2 sequence. Every admitted/read/rewound device and
inode are matched to later original held borrow. Old unchanged original
scope and pin policy, per-file deadlines and rollback still apply. No
production route or authority change.
