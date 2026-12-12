# Private streamed target-row custody

This native owner fills the value-transfer gap between SQLite's bounded BLOB
reads and the existing full-size StateImport rowset owner. A target row may have
a 16 MiB value while each incoming value chunk is at most 65,536 bytes. The
namespace, key, declared value size, received value bytes, running SHA context,
and transfer ticket remain in the process's private native arena.

The complete row becomes part of the target rowset only after `stream.finish`.
That operation computes the row digest natively, updates the existing ordered
row and target-row commitments and Merkle frontier, and links the complete row.
The existing rowset seal, immutable clone, full row retrieval, and last-reference
destruction then apply without changed row hashing domains or stored schemas.

This is a reusable staging owner. It does not issue a verified source checkpoint,
authenticate finality, recompute the application's state root, install a snapshot,
or activate production. The qualification connects an actual native SQLite digest
scan to this native row owner through an explicitly test-only transport. Combining
the held SQLite transaction, validated metadata, provider resource capability, and
rowset into one production owner remains separate work.

## Exact original semantics

The unchanged original implementation is
`trillionnium/crates/trnm-state-import/src/lib.rs`:

- `read_rows_from_connection_v0` reads complete namespace, key, and value bytes
  and calls `validate_target_rows_v0`.
- `validate_target_rows_v0` retains the bounds namespace 1–128 bytes, key
  1–65,536 bytes, value 0–16,777,216 bytes, at most 100,000,000 rows, all seven
  original forbidden authority-namespace prefixes, and strict unsigned byte
  tuple ordering by `(namespace, key)`.
- `ExportRowV0::canonical_digest`, `target_rows_digest_v0`, and `merkle_root_v0`
  supply the exact original row, rowset, and duplicate-last Merkle commitments.
- `read_snapshot_v0` keeps metadata and rows in one deferred SQLite transaction,
  checks count and target-row digest, and commits only the verified read. The
  existing native `digest_scan.hepta` performs that bounded read and digest
  verification. It publishes metadata, not a complete private rowset.

The new transport is incremental, whereas the original API receives a complete
row vector. Begin-time dimension, namespace, and order refusals therefore precede
the arrival of value bytes. The qualifier compares actual complete-row success,
row commitments, and semantic refusal results; it does not claim the original
whole-API error precedence for arbitrary malformed transport sequences.

The 100,000,000-row admission bound is preserved. Tests exercise that declared
count, a smaller actual committed count, and the bound-plus-one rejection.
They do not certify that 100,000,000 rows were allocated or processed.

## Private lifecycle

Existing wire operations `0`–`8` and `26` retain the rowset ABI, except that
ordinary append and seal refuse while that target builder owns an unfinished
stream. Source builders do not admit the streamed target-row operations.

Every accepted `stream.begin` consumes one value from the existing nonwrapping
native serial counter and returns a fresh transfer ticket. A ticket is neither a
pointer nor a new rowset handle. Subsequent chunks, finish, and cancel must present
both the live target-builder handle and its current ticket. Canceling and starting
another row never makes a previous ticket usable again.

| Operation | Opcode | Input | Result |
| --- | ---: | --- | --- |
| Stream begin | 9 | Target builder; three LE64 lengths; namespace and key | Fresh native ticket |
| Stream chunk | 10 | Builder, ticket, exact current value offset; 1–65,536 raw bytes | Total received bytes |
| Stream finish | 11 | Builder and ticket; no payload | Committed row count |
| Stream cancel | 12 | Builder and ticket; no payload | Zero |

The ordinary 64-byte request header remains `SVP00001`, followed by opcode,
handle, second argument, index/offset, key length, payload length, and reserved
word, all LE64. The second argument is the ticket for opcodes 10–12. Opcode 10
uses the index/offset field. All other reserved fields are zero. There is no public
operation that writes allocator state, received counts, SHA state, or serials.

Begin reserves enough native arena capacity for both pending allocations before
the first ownership mutation. It retains the full namespace and key, initializes
the canonical framed SHA input, allocates the full declared row storage, and
retains a separate 1,216-byte SHA/ticket context. Owner-relative slots 40, 48, and
56 hold the pending row offset, received count, and context offset. These slots
are zero in existing row handles. Offsets remain valid when the mechanical ELF
adapter grows or relocates the arena with `mremap`.

The committed row count, linked rows, existing group hashes, and byte count stay
unchanged during chunking. An early finish refuses without changing them. Wrong
ticket, duplicate offset, skipped offset, zero-sized chunk, oversized chunk, and
value overrun also refuse without changing the committed group or pending bytes.
After a successful finish, the old ticket is invalid and the context allocation
is zeroed and freed. The normal seal consumes the builder handle and issues the
existing immutable handle.

Cancel, explicit builder drop, and process close zero and free both pending
allocations. Close then uses the original two-pass rowset destruction and checks
that the entire native arena, including unused capacity, is zero. A private
invariant failure in SHA accumulation remains fatal; it is not reported as a
recoverable unchanged-state refusal.

| Status | Meaning |
| ---: | --- |
| 64 | Invalid wire framing or invalid chunk extent |
| 65 | Unknown or consumed rowset handle |
| 67 | Native serial exhausted; it never wraps |
| 68 | Wrong owner kind |
| 80 | Invalid target-row dimensions or forbidden namespace |
| 82 | Tuple is not strictly after the preceding committed row |
| 83 | Declared row count, actual row count, or maximum count differs |
| 88 | Builder already has an unfinished stream |
| 89 | Value is incomplete at finish |
| 90 | Chunk offset differs from the private received count |
| 91 | Missing, stale, or cross-builder transfer ticket |
| 92 | Chunk exceeds the remaining declared value size |

Allocation, protection, and impossible private-invariant failures retain the
existing native dispatch/exit behavior; they cannot produce a successful row.

## Qualification

Run the exact pinned toolchain and locked Rust dependencies:

```bash
python3 -B -m hia.platform.state_import_row_stream.qualify \
  --output /absolute/fresh/row-stream-evidence
```

An optional `--provider-directory` reuses a retained provider only after the
independent `readback_provider.check_provider` verifies its complete source,
native object, witness, link, and execution evidence. Without it, the qualifier
builds the real bundled SQLite provider from the original locked Cargo package.

The build captures all named source inputs, invokes the actual pinned native
compiler, retains owner/root/emitter images and the complete ELF, and checks its
source fence again. The reused mechanical ELF adapter has two image slots; the
canonical root image is retained, but this owner never returns dispatch 5 and
never invokes or claims an application state root.

The qualifier compiles the complete unchanged Rust implementation with its
original row oracle. It also compiles the original public SQLite fixture against
the actual locked crate and bundled SQLite. The real database contains values
of size 0, 1, 65,535, 65,536, 65,537, and 16,777,216. Native SQL selects every row
header and value chunk. The test transport records every raw provider request and
response, forwards actual bytes to the native private row owner, and compares
every full retained row and row hash, all three rowset commitments, and the
independently native-verified metadata digest with the original implementation.
The full-sized corpus also runs while an actual original Rust writer commits a
successor under the held WAL read; a later cold read must see the successor.

Additional controls exercise binary namespace/key boundaries, every forbidden
prefix, malformed lengths, strict order, input-frame rejection, old source-row
compatibility, pending invisibility, interleaved builders, ticket and offset
replay, cancellation recovery, consumed handles, clone lifetime, actual native
mapping growth, guarded serial exhaustion, whole-arena zeroing, and real syscall
`mremap` failure. Qualification-only private counter mutation is explicitly
recorded; it is not part of the public owner ABI.

The ordinary semantic corpus runs before mandatory syscall tracing and real
allocation-failure injection. `semantic_status` and `physical_status` report
those results separately. A machine which denies `ptrace` still records the
physical failure and an overall `FAIL`; semantic success is never substituted
for successful physical execution. The complete test requires both to pass.

The test-only SQLite column-to-row-command adapter currently holds the connection
between the two native modules. Its existence is not evidence of one production
snapshot owner, trusted application-root mapping, a finality capability, complete
snapshot installation, or closure of the overall StateImport migration gate.
