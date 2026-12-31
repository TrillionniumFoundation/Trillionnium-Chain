# Current Node persistent writer and reader

The complete persistent writer comparison now runs against the current locked
serde_json 1.0.157 Node source. The earlier test selected a reference helper
bound to the historical 1.0.149 lock and stopped before executing native code.
The new source relation retains the original SQL, writer loop, test bodies,
eight transaction histories, two native backends and process deadlines.

The current Node `lib.rs` and `store.rs` differ from the earlier source authority.
The exact reader and writer ranges used by this comparison remain byte-identical.
The new admission records both complete current files and those unchanged
ranges; the historical authority and original tests remain unchanged.

## Executed checks

| Check | Observed result |
| --- | --- |
| Current source, refusal and routing controls | 16 passed |
| Source controls and complete original WAL comparison on Linux x86-64 | 11 passed in 53.056 seconds |
| Transaction histories | 8 per backend, Direct and Selfhost |
| Fresh-process cold readbacks | 6 per backend |
| Linked writer calls | 1,292 across both backends |
| Linked reader calls | 182 across both backends |
| Native head ABI controls | 210 per backend |
| Locked Rust/Cargo | 1.95.0 |

The comparison covers staged writes, committed reads, rollback, held readers
and cold reopening. Complete observed streams are retained in
[wal.stdout.raw](wal.stdout.raw) and [wal.stderr.raw](wal.stderr.raw).
[validation.json](validation.json) records exact sources and run identity.

The formal component collector now selects this complete current writer method
under the current dependency lock. Its source and route controls retain the
original writer's partition identity. Unknown locks, incomplete rosters and
altered historical bodies are rejected. No source control is counted as an
execution of the SQLite comparison.

This closes the current persistent writer/readback comparison. Whole-Node
ownership, other history roles, cross-target qualification and retirement of
the retained packages remain separate obligations.
