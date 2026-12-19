# In-transaction event shape and hash admission (M12 slice)

This disposable qualification extends the [physical hash-checked snapshot](../generation_sqlite_snapshot_checked_v2/).
When the actual SQLite provider returns the event BLOB, native HIA validates
the provider transcript, copies the exact BLOB into an independently owned
loan (bounded to 16,384 bytes), and runs the original HIA Borsh
`gev2_validate` on that loan. The loan is closed and dropped before advancing
the cursor. The existing native event-root comparison still runs before row
retention. Neither the carrier nor an application callback classifies the
row; both checks happen while the original read transaction is held.

The physical test uses the unchanged original Rust witness and the readback-
checked native TaskKernel SQLite provider in both pinned backends. It
compares the exact original capture, tests an independent writer during
held WAL read, and changes a genuine row's enum tag, UTF-8, length, or
trailing-byte shape in private SQLite copies. The altered rows have correct
recomputed roots so the physical hash-only snapshot accepts them while this
variant refuses them at the actual payload callback before commit/publication.

This qualifies structural Borsh decoding only. It does not reconstruct
business state, enforce owner or recovery authority, run production traffic,
or authorize native writes.
