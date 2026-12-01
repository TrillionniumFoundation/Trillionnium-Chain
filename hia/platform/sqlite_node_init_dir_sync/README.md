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
