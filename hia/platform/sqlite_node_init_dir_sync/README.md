# Original SQLite initialization directory synchronization

This private Linux x86-64 HIA image performs real `fsync` on an inherited
already-open read-only directory description, fd 0. It neither accepts a
path or argument nor opens or writes a file. It checks the original
descriptor is a directory, refuses path-only descriptors, and closes
its duplicate before successful exit. Errors are not repeated in Rust.
The independent assembly reconstruction is never executed; only matching
HIA-emitted stock images execute.

The same locked original Node is exercised both without and with an
isolated replacement for just its directory sync syscall, in legacy and
authenticated-state modes. The first native sync follows the original
marker creation and precedes the init-intent cut. The second follows the
real SQLite commit and marker removal. The original directory identity,
marker bytes, cold recovery and subsequent warm reopen match the
unmodified path. No production, arbitrary directory access, power-loss
or cross-platform guarantee follows.

A separate composed original-run check arms the existing HIA canonical
encoder, original-description write/sync, bounded marker reader, and
directory sync together. The actual writer and the two later readers have
their original separate open descriptions, bound to the same marker inode.
An ordinary different genesis context is rejected before SQLite exists;
the original can still recover and reopen under the correct context.

The composed lane also returns a controlled error at the original
post-commit cut, while the original marker still exists and before the
directory cleanup sync. A read-only SQLite connection confirms committed
genesis. The wrong context must still refuse without modifying either
inode or the retained marker bytes; correct cold recovery removes and
syncs the marker without running the genesis transaction again. This is
an original error-return boundary, not a disk failure or power-loss test.
