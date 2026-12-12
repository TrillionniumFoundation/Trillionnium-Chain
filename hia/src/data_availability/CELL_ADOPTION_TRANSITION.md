# Local Cell adoption transition

This private HIA kernel preserves the pure `transition` in the retained
`trnm-data-availability/src/cell/adoption/store.rs`. Its inputs are typed facts
from an already-audited catalog and selection history. It does not authenticate
those facts, construct a decision, verify evaluation evidence, or mutate any
state. It is not connected to production and grants no adoption authority.

The 201-byte CAD1 frame has magic, original action tag 1–4 (Adopt, Defer,
Retain, Rollback), boolean candidate-presence, selected-presence,
parent-presence, and history-membership bytes, followed by the candidate,
current and parent 64-byte commitments. A presence byte of zero ignores its
slot; the fixture encodes absent slots as zero bytes. No output or scratch
span is read or written.

Return values 0, 1, and 2 mean no selected version, keep current, and choose
candidate. Codes 10–15 preserve the original absent candidate, Adopt already
selected, Adopt wrong parent, Defer selected, Retain noncurrent, and Rollback
without a different retained selection errors, respectively. Code 256 rejects
a physically invalid private frame. The existing owner has earlier policy,
catalog, request identity, capacity, and stale-snapshot checks that this
kernel does not perform.

Qualification invokes the actual frozen Rust function on bounded relation
cases. A disposable exact Rust workspace also observes those same original
Rust calls in the existing SQLite CAS and cold journal-audit tests. Both
pinned native backends compare every recorded choice afterward. The actual
original SQLite owner still makes every durable decision, including on a
precommit cut or retry after a lost response; the comparison is not a live
native commit gate. Retain and Defer do not prove NoUpdate, FinalUse,
learning, or cross-user adoption.
