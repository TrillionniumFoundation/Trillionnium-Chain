# Cold selected Cell guard

The private SCG1 kernel mirrors two original relations in the actual
`trnm-cell-adoption verify-selected` path: the six current execution pins
must be nonzero and equal to the independent policy, and the full audited
TAS1 must equal the caller's expected TAS1 while selecting the requested
TCV1 commitment. The second relation uses the original writer-reserved
SQLite transaction, after its normal cold audit and before the complete
cache callback. This kernel consumes already decoded typed facts. It neither
opens the store nor proves the identities were independently configured.

Mode 1 contains SCG1, a byte 1 and two six-pin regions of 192 bytes each,
current first. Status 10 means a zero current pin, before status 11 for a
pin mismatch. Mode 2 contains SCG1, a byte 2, the two TAS1 lengths (141 or
205 each), the requested 64-byte commitment, and the two full TAS1 values
in audited/expected order. For canonical typed snapshots, byte equality is
field equality. A stale snapshot, absent selection or wrong selection
returns 20. Status 0 matches the relation; malformed private shape returns
256. No output or scratch bytes are changed.

A disposable, source-anchored original Rust workspace compiles the complete
locked CLI and original adoption integration tests. Observation retains the
original owner, cache callback, stderr/success behavior and SQLite authority.
It compares the typed native guard observations to the same original Rust
operations and binds successful requests to actual cache-readback identity.
It also observes a real cache-byte refusal. Neither HIA backend performs or
authorizes model execution, FinalUse, consensus, or independent evaluation.
