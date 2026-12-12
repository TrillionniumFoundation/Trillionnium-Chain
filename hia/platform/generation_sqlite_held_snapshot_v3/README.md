# Native snapshot with a held Generation V2 write transaction

This private leaf keeps the actual SQLite connection and write transaction
open across a complete journal scan. The coordinating owner can replay and
append on that same transaction. The leaf reuses the retained fenced scanner's
schema query, pinned journal identity, ordered raw rows, native Borsh admission
and per-row SHA-256 checks. No original v2 source changes are required.

## Original transaction boundary

The retained Rust `NativeGenerationStoreV2::update` executes BEGIN IMMEDIATE,
loads the entire journal, makes and applies its event, performs INSERT and the
metadata compare-and-swap, loads again against expected state, then commits.
It subsequently loads in another read transaction. The last load validates the
committed prefix and permits a valid later suffix. This leaf supplies scan
boundaries; the coordinator supplies business replay, append, write COMMIT and
complete expected-prefix comparison.

## Initial private entry

`f0(readbuf, mutbuf, mutbuf) -> u32` requires an exact 1 MiB state and at least
1328 workspace bytes. The state starts zeroed and belongs to one retained actual
provider. Input is `journal_identity[32] || pathname[1..512]`. Native code performs
the existing no-follow main-file and sidecar inspections, requests
READWRITE|NOFOLLOW without CREATE, and begins an IMMEDIATE transaction.

Return 198 requests a provider operation at state offset 256, with phase,
opcode and request extent at offsets 0, 8 and 16. The carrier must inspect the
full 64-bit foreign return, refusing a nonzero high word. It transports the
request without choosing SQL or validating business values.

After complete validation and actual SELECT finalization, return 0 means the
**private held boundary**: phase 24, opcode 0, request extent 0, snapshot extent
at offset 24, database handle retained at 32 and statement handle zero at 40.
This boundary is neither COMMIT nor external successful publication. The same
provider/connection remains owned by the coordinator. On refusal, that owner
must reset/free actual resources; the leaf does not fabricate a rollback reply.

Raw snapshot bytes begin at state offset 4096:

| Relative offset | Field |
| --- | --- |
| 0 | Journal identity, 32 bytes |
| 32 | Original configuration, 100 bytes |
| 132 | Event count, little-endian u64 |
| 140 | Event-chain head, 32 bytes |
| 172 | Repeated sequence u64, root 32 bytes, length u64, raw event |

## Same-handle continuation

Only phase 24 accepts the exact 188-byte private command:

| Offset | Field |
| --- | --- |
| 0 | Eight ASCII bytes `GHS3RPT!` |
| 8 | Mode, little-endian u64 |
| 16 | Expected journal identity, 32 bytes |
| 48 | Expected configuration, 100 bytes |
| 148 | Expected event count, little-endian u64 |
| 156 | Expected event-chain root, 32 bytes |

The coordinator derives these fields from native retained state and proposal;
its public API must not accept caller-supplied expected-head decisions. The
command identity/configuration must equal the preceding raw snapshot. Expected
172 bytes are retained at state offsets 2048–2219; slots 216 and 224 hold the
comparison-enabled flag and mode. Slot 248 is reserved for actual carrier status.

Mode 0 rescans within the existing write transaction, without OPEN, BEGIN,
COMMIT or CLOSE. It resets row cursor, seen count and previous-root pointer,
then validates every row again. The complete 172-byte observed header must
match the expected header before return to phase 24. The coordinator additionally
compares the complete raw journal and business state before write COMMIT.

Mode 1 requires the actual write COMMIT to have completed while retaining the
connection. Native code issues `BEGIN DEFERRED` for a normal read transaction, validates the full
journal, requires identity/configuration equality and
`actual_count >= expected_count`, then executes read COMMIT, finalizes it and
closes the connection. Success is phase 23/opcode 3 with both handles cleared.
The leaf does not independently establish that the expected root is at the
expected prefix in mode 1. Before publishing, the native coordinator must compare
the entire committed raw prefix and replay the full observed history including
valid suffix events. Requiring the latest head to exactly match the earlier
committed head would incorrectly reject original Rust behavior.

## Reuse and source binding

`fenced_binding.hepta` contains the retained fenced `f0` with only its name
changed to `gsh_fenced_step`. `binding.py::bind_sources` verifies the fixed body
hash, declaration change and metadata, and returns its source inputs for the
coordinator's receipt. The wrapper changes lifecycle and private header checks;
it does not copy the schema query, Borsh algorithm or event-chain hash.
`component-fragment.json` describes only the new include entries.

## Normal-path qualification and scope

The test builds the actual provider, loads two unchanged original Rust journals,
and runs both stock native backends. Each scenario performs the held write
scan, same-handle mode-0 rescan and mode-1 read through actual COMMIT/CLOSE. It
compares every snapshot byte and cold-reopens with the actual original Rust
owner. One mode-1 input names an earlier valid prefix, exercising permitted
suffix observation.

The disposable fixture host performs one actual provider COMMIT between modes
to establish mode 1's documented precondition. Its transcript explicitly marks
that setup as outside the native leaf. Integrated qualification must separately
cover the coordinating owner's native write/COMMIT path. This normal-path test
adds no fault injection or crash cases.

The 1 MiB raw-snapshot capacity remains. This leaf does not qualify a production
Node, recovery witness authority, rollback/reorganization behavior or retirement
of the Rust owner. Existing pre-open lstat also does not establish
path-to-open-descriptor identity against pathname substitution.

The original open-policy setup is also a separate boundary: this leaf does not
set the Rust owner's five-second busy timeout, explicit `synchronous=FULL`, or
`journal_mode` configuration. Its qualification establishes the held update and
readback protocol on the pinned actual provider, not equivalence of the whole
original store-open policy.
