# Native HIA current readback v11

This additive owner implements the normal current-readback decision of the
original Node V3 owner. The HIA continuation validates two complete physical
journal snapshots, derives the original SHA-512 recovery context and checkpoint,
compares the real authenticated witness result, and then projects all nine
original readback fields. Its private opaque owner retains a quarantine bit
between calls. Authentication remains the real Rust WitnessClient::current
boundary. The original Node V3 constructor, authority provisioning, witness
crypto/service, Node mutation APIs and SQLite provider are not retired.

The original owner and its tests remain unchanged. This module does not replace
the public Rust API or qualify production activation, independent administration,
all errors, rollback scenarios, deadlines under interference, or a live-use lease.

## Ordering and state

The initial GCN1 frame captures journal32, configuration100, a reserved zero32,
path length, independently configured recovery context64 and an exact pathname.
The authentication adapter constructs the original WitnessBinding and checks its
independent binding pin. Supplying the context alone is not authentication.

HIA phase1 requests the first frozen fenced read-only snapshot. That leaf performs
the original nofollow path checks, transaction, complete ordered SQLite read and
actual close. Its carrier then resets and frees the real provider. HIA applies
the frozen no-proposal replay to all retained events, checks the final head, and
derives the original context and checkpoint. It checks the configured context
before requesting Current.

Phase2 accepts the actual authenticated callback packet: an eight-byte
little-endian status followed, on success, by the original 72-byte checkpoint
(big-endian sequence and 64-byte root). HIA compares every checkpoint byte.

Phase3 takes a second independent complete read-only snapshot. HIA validates its
full history and rederives its checkpoint before comparing to the authenticated
point. Only after equality does it invoke frozen v8 record selection and the
complete nine-field GRB8 projection. The private captured second frame remains
the source of every optional span.

Errors during phase1 or phase2 set the HIA quarantine word. Finishing a request
does not clear it. A second-stage record miss returns private108 after full
history admission and checkpoint comparison. It maps to the original public
NativeBudgetErrorV1::Invalid("GENERATION_UNKNOWN") in the normal oracle and does
not add a quarantine. The original public call likewise does not quarantine
every second-stage readback error.

The first checkpoint stage never queries the requested ID. The write-side
gpo_fold is not used: it also applies a proposed event.

## Native ownership and ABI

The C header documents the four exports. The hand-authored Linux x86-64 SysV
carrier is emitted by the actual HIA emitter, then independently checked against
the assembler object. No C compilation supplies this carrier. Both backend
images must emit the identical complete object. The final link checker reads the
entire carrier text, all four public extents and every external relocation target.

An owner is thread confined and has one live borrower. Callback contexts must
outlive it. The real current callback is required. The optional audit callback is
a trusted read-only observer returning void; it supplies no business value or
acceptance decision. The normal gate uses this observer to retain exact state,
snapshots and actual provider lifetime counters. Audit-disabled operation is not
a separately measured normal profile in this gate.

Persistent allocation:199488 bytes. State is at64 with65536 bytes, work at65600
with133120 bytes, captured constructor at198720 with capacity768. The HIA fence
is state40, separate from the transport busy word at owner40. Per-call arena is
1067008 bytes; its complete layout is in the ISA source.

Each snapshot uses its own provider and the unchanged196640 leaf-call budget.
The only allowed provider opcodes are2,3,5,7,8,9,15. The successful leaf's
phase23/op3 and actual terminal return are checked; closed token numbers are not
invented as zero. Both providers are reset and freed before public projection.
The per-call arena and work are actually erased before the final copy. Closing
the opaque owner erases its full persistent allocation before free. These erasure
claims cover the carrier arena and scratch allocations. Frozen replay map owners
are dropped using their original implementation; this profile does not claim
that those inner maps are wiped.

## Actual normal qualification

Run python3 -m unittest
hia.tests.test_settlement_generation_sqlite_readback_current_v11.

The gate builds a fresh locked original Node library and the actual public Rust
adapter. It builds a fresh original SQLite provider and both actual HIA backends.
The driver uses original development Node reservations, original V3 prepare and
cancel fixture writers, real Linux CLOCK_MONOTONIC, RustCrypto ML-DSA-65 signing
and canonical verification, real UnixStream transport and DurableWitness.

The six normal groups are prepared, repeated, appended, cancelled, cold and
valid-history unknown. Unknown is followed by a known-record observation on the
same owner to measure that it remains usable. There are seven current calls per
backend, two independent snapshots and one real Current callback per call.
Cold recovery reopens the actual witness using a checkpoint authenticated before
the service stopped; it does not derive that retained checkpoint from the reopened
database.

Both native scenarios complete before a separate original-public scenario runs.
The oracle receives normal input files and a fresh fixture directory. It receives
no candidate image, body, selector or result. It invokes original
NodeGenerationOwnerV3::readback_current and serializes all nine fields with the
original Borsh implementations. Both whole bodies and every original field are
compared. Candidate and original fixture mutations are explicitly retained Rust,
not migrated work. No proof executor/verifier callback is exercised or mocked.

Raw signed exchanges, two actual snapshots per read, source and binary intervals,
native continuation states, original fields, stdout/stderr and failure receipts
remain in the evidence output. The dedicated evidence environment variable takes
priority; otherwise RUNNER_TEMP/hia-observations/generation-sqlite-readback-current-v11
is used. Without a runner, mkdtemp creates a retained directory. The final receipt
is not deleted by TemporaryDirectory cleanup. Missing toolchain or authority
dependencies fail the gate; there is no successful stub or silent skip.
