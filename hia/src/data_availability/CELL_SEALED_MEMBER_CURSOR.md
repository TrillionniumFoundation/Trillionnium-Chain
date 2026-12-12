# Bounded sealed member reader cursor

This private native operation models the logical cursor of the original
`CellSealedLoaderFileV1` on an already-sealed immutable descriptor. It is
after CSC1 assembly: it moves no payload and does not build a cache plan.
The exact 33-byte input is an operation byte followed by little-endian u64
current cursor, declared extent, operand and actually returned count. For
Start/Current/End (0/1/2), the result is the next cursor; in relative
operations the operand is a two's complement i64. A valid cursor can exceed
the member extent. An invalid relative seek returns 1 without writing output.

Read plan (3) returns the lesser of the requested count and remaining
extent, or zero at/after EOF. Complete read (4) advances only by the
actual count, not the planned amount. Impossible counts return 2.
The OS-facing owner does not call the completion operation for I/O errors.
Success writes one little-endian u64 and leaves the output suffix unchanged;
102 means short output and 256 means malformed private shape. Scratch is
never modified.

The two frozen Rust fixtures use the original sealed Linux objects and the
real tensor verifier, not a mocked reader. The temporary observation checks
real device/inode identities and the unchanged common OS descriptor offset,
the original interleaved logical cursors and cross-window bytes, original
seek refusals and EOF, and the actual positional I/O return. Synthetic
controls exercise a short successful I/O and impossible count, without
claiming those outcomes were witnessed on the genuine sealed files. Both
pinned HIA backends compare the complete ABI result and untouched buffers.
This is not a live dispatch: Rust still owns the FD, OS calls, data bytes,
cancellation, binding to pins, and any evaluation or adoption decision.

```sh
python3 -B -m unittest -v hia.tests.test_da_cell_sealed_member_copy
```
