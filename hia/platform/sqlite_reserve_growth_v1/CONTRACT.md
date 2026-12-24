# SQLite ordinary reserve-growth decision (explicit selected native profile)

Original Rust owner: exact `trillionnium/crates/trnm-sqlite-io-boundary/src/ledger.rs`
SHA-256 `ccfd0dd5fbc5f18067da5450d94cfca70bfef51be43632856668c4981761afe7`.
The unchanged bounded standalone reservation replay remains historical evidence.
The selected owner is a separate pure HIA plan used by the three ordinary
VFS xWrite, xTruncate and xShmMap growth reservation call sites. Default
continues to call the original Rust method. The selected ledger module
includes the unchanged original Rust file and retains the original concrete
receipt serialization, mutation order, peak and cleanup ownership.

Eight LE64 input words: policy (0 ExactV1, 1 Reserve64KiBV2), existing
failure presence (0/1, never a restricted reason enumeration), actual
lifecycle count, operations, denied, requested endpoint, slot observation
(0 absent, 1 occupied, 2 invalid index), current watermark (zero for absent
or invalid slot). Length 64 exactly; output capacity at least 56. All
other scalars are full-width; no additional business state cap.

Seven output words: saturated operations, initial decision denied counter,
action (0 prior failure, 1 evidence margin refusal, 2 extent refusal,
3 absent slot, 4 original delayed index panic, 5 admitted watermark/event
plan), current/new high water, event bits (0 none, 1 V1, 3 V2), optional
request value, planned SQLite result (0, 10 IOERR or 13 FULL).
Native status 0 means a valid plan only, not actual storage acceptance;
100 malformed geometry/scalars, 102 short output. Input is checked before
capacity, capacity before scalar decode. No scratch or suffix changes.

Prior existing failure takes precedence over evidence margin, which takes
precedence over pre-growth length cap, which precedes indexing. V2 reservation
rounding is exact at the original 64 KiB quantum, and the record is requested
only if endpoint exceeds the prior high-water, preserving the original
event semantics even for arbitrary full-width watermark observations.
The original Rust receipt body may subsequently refuse NOMEM/FULL or
sequence overflow after high-water/peak update. No synthetic receipt is
substituted, no failure/cleanup is skipped and no event capacity is widened.
The native plan is not a proof of receipt success, physical SQLite owner
migration, whole-node/production/cross-target qualification, or retirement.
