# Native durable handoff transitions

This owner implements the four original SQLite handoff transitions from
ProjectedDelta through RuntimeReady. HIA selects and validates each successor,
computes its complete canonical record digest, performs the revision-and-digest
compare-and-swap, and controls commit, physical synchronization and cold
readback. The mechanical provider executes the requested SQLite and filesystem
operations and returns their actual results.

The owner imports the already qualified fence transaction machinery and complete
handoff decoder. Its five own functions parse the command, select the transition
and assemble the next record. It does not duplicate the SQL, CAS, synchronization
or readback implementations in separate installation and readiness owners.

## Authority and remaining work

These operations preserve the original public value boundary. The supplied
installation identity, receipt, readback, cutover agreement and readiness receipts
are checked against the retained handoff record. This boundary does not itself
own the external state store, verify consensus finality or cutover signatures,
or obtain receipts from real M01/M02/M08 owners.

The accepting verifier and root builder used to create disposable original test
databases are exact retained code from the original crate's cfg(test) fixture.
They are never called by HIA or promoted into production trust. The native rowset
owner separately proves retained row content and lifetime; it does not issue
VerifiedExportV0 or a verified source checkpoint capability.

Native verified-source initialization and projected_delta still require the
missing real finality/checkpoint custody and application-row-to-state-root
contract. No boolean callback or fixture label supplies those prerequisites.
The four operations here do not claim to close that remaining authority chain.

## Command and retained data

The first input is a u64 little-endian payload span, one opcode byte, its exact
fixed payload, and the canonical absolute database path. The span includes the
opcode and excludes both the eight-byte span itself and the path. HIA requires
the span to match the opcode's exact value width before copying payload bytes or
observing a path. The mechanical host encodes the actual supplied byte length;
it does not validate fields or manufacture a native refusal. This frame boundary
prevents a truncated value from consuming a following path prefix.

Paths are 2–512 bytes and must pass the unchanged native path and sidecar preflight.
Unknown opcodes, malformed widths, missing files and linked paths refuse before
SQLite opens.

| Opcode | Transition | Required prior phase | Payload bytes |
| --- | --- | --- | ---: |
| 3 | durable_install_v0 | ProjectedDelta (2) | 376 |
| 4 | readback_cas_v0 | DurableInstall (3) | 240 |
| 5 | cutover_agreed_v0 | ReadbackCas (4) | 176 |
| 6 | runtime_ready_v0 | CutoverAgreed (5) | 99 |

Payload fields follow the original durable encoding: digest bytes are unchanged
and every u64 is big endian. Operation 3 contains store identity (32), installation
receipt (104), then full readback (240). Operation 4 contains that full readback.
Operation 5 contains plan, target root, target genesis, signed weight, required
weight, signer-set digest and agreement digest. Operation 6 contains three
33-byte module-and-digest receipts in M01, M02, M08 order.

The full readback consists of six digests (plan, schema, source context, target
context, rows, state), row count, generation and last-delta digest. All 240 bytes
participate in CAS. Installation requires the original exact root/context/row
bindings, nonzero identity and delta, and linked nonzero generation. The original
public handoff method permits the full u64 row-count and generation values; this
owner does not invent a smaller bound from another API's SQLite metadata profile.

Cutover recomputes the original length-prefixed
trnm.migration.cutover-agreement.v0 hash. The public agreement-record canonical
domain is different and is refused in this transition. Weight comparison is
unsigned u64 and requires a positive threshold. The handoff value method, as
originally implemented, accepts a zero signer-set digest when the complete
agreement hash and other fields agree; no signature-verification claim follows.

Readiness validates all three nonzero receipt digests and exact module order.
Equal digest values in different correctly typed slots remain allowed by the
original value method. Fenced and all out-of-order phases refuse. Every successful
transition increments revision once and retains all unrelated prior fields,
including rollback floor and earlier optional fields.

The unchanged transport returns 198 for a provider continuation, 100 for a closed
refusal, and 0 only for the complete cold successor. It does not export original
Rust error strings as separate ABI codes. All semantic refusals happen before an
UPDATE; the test retains the actual original diagnostic and confirms both stores
remain unchanged.

## Transaction and publication

The writer observes and validates the existing database, configures SQLite, and
enters BEGIN IMMEDIATE before reading its predecessor. Its UPDATE requires both
the captured revision and captured canonical digest. It requires exactly one
affected row, then checks the actual COMMIT result.

After commit it completes the real checkpoint and connection close, opens and
fsyncs the database file, opens and fsyncs its parent directory, and checks both
descriptor closes. It then repeats path observation, opens a fresh SQLite
connection, enters a held deferred read transaction and compares the complete
successor bytes with its retained expectation. Only the final read transaction
and connection close permit publication.

Failure before commit leaves the predecessor. Failure after commit can leave the
successor durably observable while the operation refuses to publish success.
A concurrent writer that changes the record after commit is detected by complete
cold readback comparison. Revision exhaustion at SQLite i64::MAX refuses with no
write. These are the existing original store semantics, including ambiguous
post-commit failure outcomes.

Path preflight and later opens retain the existing pathname TOCTOU limitation.
The fixture requires a private directory, and this owner does not claim a
descriptor-relative hostile-directory security boundary. Process SIGKILL controls
exercise real rollback/reopen behavior; they do not simulate machine power loss.

## Fresh qualification

Run with the pinned compiler/toolchain and locked Rust graph:

    PYTHONDONTWRITEBYTECODE=1 python -m unittest -v \
      hia.tests.test_state_import_sqlite_handoff_transition

For durable structured evidence, set HIA_HANDOFF_EVIDENCE to an absolute, new
directory. The test retains its generated original adapter, native build receipt,
all actual native observations and original diagnostics, source input hashes and
before/after source checks. This evidence path is a test output only.

The differential uses the original compiled crate and its public
SqliteMigrationHandoffStoreV0 methods. Disposable installation fixtures obtain
their receipt and readback from the actual original incremental SQLite store.
Each successful native result must equal the complete freshly reopened original
record, including digest, revision, optional markers and all retained bytes.

Controls cover all six prior phases and their fenced forms, all 240 individual
readback byte changes, every installation binding, full unsigned values, cutover
domains/weights/digests, readiness order and zero digests, malformed commands,
corrupt storage identity/digest and revision overflow. Each of the four
operations independently exercises a real blocked writer, held reader,
post-commit interleaving writer, actual SQLite COMMIT IOERR, file and directory
fsync EBADF, and SIGKILL after update, commit, file sync and both syncs.

The fault host invalidates actual retained descriptors or kills its isolated
process. It never forges a success/failure reply, substitutes a root callback,
or chooses the transition on HIA's behalf. A published PASS requires the complete
suite and unchanged bound source inputs. Earlier implementation files lost with
the previous executor are not restored by assertion, and their old test results
are not used as evidence for this new owner.
