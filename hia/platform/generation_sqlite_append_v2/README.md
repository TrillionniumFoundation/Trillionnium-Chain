# M12 private physical SQLite CAS qualification

This HIA continuation uses the pinned TaskKernel native SQLite provider.
Its SQL is fixed in native source. It opens an existing disposable fixture
with READWRITE and NOFOLLOW, disables trusted schema, starts BEGIN IMMEDIATE,
and checks exact original table DDL, application/schema versions, table
count, and a singleton with the pinned Borsh configuration, journal identity,
old sequence and root. It binds the candidate event in INSERT and checks that
one row changed, performs the original old-head compare-and-set UPDATE and
checks one row changed, then COMMITs and CLOSEs. No publication precedes
physical CLOSE.

The first loan is journal ID (32), configuration (100), candidate old and
new sequence/root pairs (80), payload length (LE u64), payload (1–16,384),
and the NUL-free owned path (1–512). The sequence fields must be nonnegative
SQLite INTEGER results with exactly one increment. The continuation state
is 65,536 bytes. Later calls use the actual provider response. Status 198
exposes only the next provider action; status 0 exposes the 40-byte new
sequence/root pair. Refusal status 100 exposes no result. If the provider
returns an error or transport is cut, the qualification carrier resets the
provider and closes all capabilities. Precommit cuts roll back; a cut after
COMMIT is durable uncertainty, not rollback or permission to append again.

The fixture carrier only opens disposable test databases. Tests first use
the native append value candidate, then replay a removed actual third event
onto its retained original prefix, exercising the real fixed SQL path and
using the original locked Rust owner to cold-reopen the database. Cuts after
INSERT, CAS UPDATE and COMMIT discriminate rollback from durable uncertainty.
Synthetic wrong pins must not reach INSERT.

This private path does not itself compute and check the event candidate,
run full journal/state replay in the held write transaction, establish
recovery authority, enforce the original filesystem/sidecar fences, invoke
a production path, or retire the original owner. The test's expected
old prefix is from the disposable original SQLite owner.

Initial local setup rejected a traversing Cargo home path and an initial
assembly smoke run rejected duplicate SSA identifiers. Neither emitted a
successful native execution observation. The qualification uses the corrected
source and canonical absolute dependency paths.
