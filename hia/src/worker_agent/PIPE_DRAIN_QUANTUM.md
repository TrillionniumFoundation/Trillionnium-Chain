# M09 worker pipe drain quantum

`pipe_drain_quantum.hepta` implements the finite control/accounting of one
retained Worker `drain` call. Per invocation it consumes no more than eight
actual observations from one pipe. It preserves the 8,192-byte per-read
bound, previous successful byte reservations on error, EOF ownership,
WouldBlock, and Interrupted before proceeding to the next attempt. The
caller can pass the remaining combined stdout/stderr budget to the next
stream. Its maximum is the original 8 MiB.

The private input is 29 bytes: pipe-active (0/1), remaining budget (LE u32),
then eight pairs of read kind (u8) and read byte count (LE u16). Read kinds
are EOF (0), bytes (1), WouldBlock (2), Interrupted (3), and I/O error (4).
Only byte observations have nonzero lengths. Those that the original loop
would not consume after stop or with no pipe are ignored. The eight-byte
output is outcome (0 normal, 1 shared budget exceeded, 2 I/O error),
progress (defined as zero on error), pipe-active, attempted read count,
and remaining budget (LE u32). Status 100 rejects malformed consumed
input without touching output or scratch. Normal encoding returns 0 and
leaves the output suffix unchanged.

The differential compiles the unchanged retained Rust `drain` body with a
private fixture caller. It supplies finite boundary vectors and also
captures real output observations from a confined, self-spawned fixture
child's stdout and stderr, with both sufficient and one-byte-short shared
budgets. It compares both pinned HIA emitters with the original Rust
observations. This component does not perform syscalls, transfer pipe bytes,
verify child identity, decide wait/reap order, or establish production
Worker ownership.
