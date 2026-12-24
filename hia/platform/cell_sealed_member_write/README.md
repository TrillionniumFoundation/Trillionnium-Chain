# Original sealed-loader block writer

A disposable fixture replaces only the original `file.write_all(block)`
in the archived Rust loader, and runs the actual unmodified tests on
both their native-enabled and independent original paths. Rust owns
the same freshly created Linux NOEXEC anonymous file for the entire
original operation. It grants a duplicate of the same open description
on fd 1 to a single fixed image, and sends one closed record on fd 0.

The record is `CSW1\0\0\0\0`, four little-endian u64 words (the original
committed cursor, byte count, kernel device and inode), and the exact
original block. Blocks are 1–65,536 bytes within the 1 MiB fixture cap;
there is no path, descriptor selector, or mode option. Before writing
it checks a regular anonymous inode with the exact initial mode, only
the NOEXEC seal, writable non-append flags, and both current extent and
shared offset equal to the original committed cursor. It receives the
complete declared bytes and EOF before writing. The write loop checks
every return, and the final metadata and both parent and child positions
are rechecked without any repositioning. No forced progress, partial
success, or original fallback is used on a native error.

The two stock HIA compiler paths emit the same reviewed 661-byte static
ELF. The checked-in assembly provides independent byte reconstruction;
no assembler-generated binary is the runtime input. Original Rust
still checks deadline and cancellation before and after each write,
sets mode and seals, verifies the complete post-seal digest, rewinds,
and decides whether to publish. The unchanged original corruption and
cancellation tests still require no partial bundle and closure of all
unpublished FDs. No production dispatch or authority change.
