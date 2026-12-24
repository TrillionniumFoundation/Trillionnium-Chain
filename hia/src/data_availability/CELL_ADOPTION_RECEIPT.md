# Local Cell adoption receipt commitment

This bounded HIA kernel computes the byte commitments of the original
`store::evidence_set` and `CellAdoptionReceiptV1::new`. It operates on already
audited original in-memory values. It is separate from CAD1: the selection is
already known, and this kernel never evaluates a proposal or chooses it.

The private CAR1 input is magic, a big-endian u16 TAD1 length (308 or 372),
a u8 evidence count (1–16), and an optional-selection tag (0 or 1), then
the original complete TAD1, that many ordered 64-byte evidence commitments,
and one 64-byte selected commitment only when tagged present. It checks the
complete extent and nested TAD1/TAS1 structural shape. The original typed
owner remains responsible for validating identities, membership, ordering,
policies, history, and decision correctness.

HIA hashes the candidate and ordered evidence using the original
`TRNM/Cell/LocalCandidateEvidenceSet/v1\0` domain. It hashes the original
TAD1, evidence digest and serialized selected option using
`TRNM/Cell/LocalAdoptionDecision/v1\0`. It publishes the 64-byte evidence
digest followed by the original TAS1 encoding: original policy, checked
revision increment, selected option, and decision history digest. Exactly
205 or 269 bytes are written, without changing the output suffix. The
scratch extent is 132128 bytes, including the existing SHA-512 arena.
Status 256 is structural refusal, 257 is revision overflow, 102 is short
capacity, and 103 would report an internal hash failure. No refusal
publishes output.

The differential test uses the same real original Rust owner, Cargo graph,
SQLite CAS and cold readback tests as CAD1. A disposable overlay observes the
actual original typed receipts before writing and during journal replay.
Both pinned HIA backends compare the complete bytes after observation; they
have no database or evaluator authority. This does not prove NoUpdate,
FinalUse, evaluation, or model adoption, and no published schema or process
route is changed.
