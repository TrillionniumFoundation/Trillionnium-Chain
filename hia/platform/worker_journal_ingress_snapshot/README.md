# Complete immutable ingress snapshots

This Linux x86-64 owner implements the active Worker operation
`load_ingress_snapshot`: complete raw journal admission, complete typed ingress
decoding, then SHA-256 of the exact bytes that were decoded. The same owned raw
allocation stays live through the last successful decoder call and the hash.
It is not reopened, reconstructed from JSON, or replaced by a host callback.

The original functions and records remain in
[`main.rs`](../../../trillionnium/crates/trnm-worker-agent/src/main.rs) and
[`worker_journal.rs`](../../../trillionnium/crates/trnm-worker-agent/src/worker_journal.rs).
This component does not activate a replacement Worker or retire a Rust package.

## Native composition and operation order

The implementation composes the actual
[`worker_journal_typed_read`](../worker_journal_typed_read/README.md) reader,
its genuine HIA line planner and complete ingress decoder, and
[`journal_snapshot_digest.hepta`](../../src/worker_agent/journal_snapshot_digest.hepta).
The digest object is freshly built and must retain SHA-256
`ffbc126f5f4bf8e52b05ea4d7226bca0204055716d6d45f64254939fbdcad9c8`.
Its narrow symbol rename is checked independently of instruction semantics.

The admitted reader preserves the original filesystem and shared-lock checks,
64 MiB raw limit, final LF, whole-input UTF-8 validation, and 100,000 nonblank
record limit. All these checks finish before the first typed decode. Every
nonblank line is decoded in its original physical order. A typed error stops
the operation without publishing an owner; the digest call occurs only after
all records succeed. Hashing includes every raw space, CR, LF, and blank line.
Missing paths retain empty records and the SHA-256 digest of the empty input.

`authoring/compose_adapter.py` admits one exact existing typed-reader adapter
and applies individually checked source edits. `adapter_linux_x64.S` remains
the explicit reviewed ownership, allocation, syscall, and ABI boundary. The
HIA constructor emits that exact object, while the native business digest and
record parsing execute genuine HIA code. An object-emission identity check is
not a claim that the platform sequencing itself has been rewritten as genuine
HIA control flow. Python, assembler and linker remain build/test tools.

## Public ownership contract

[`worker_journal_ingress_snapshot.h`](worker_journal_ingress_snapshot.h)
declares `read`, `digest`, `metadata`, `record`, `view`, and `release` exports.
All caller inputs and writable outputs are live, disjoint owned regions.
Only a successful `read` creates an owner. A refusal leaves the caller's
owner-output slot unchanged. The existing complete typed error structure
retains reader/JSON phase, diagnostic fields, and physical line coordinates.

The returned `WJTRD01` immutable view keeps the existing 160-byte header,
40-byte indices and complete record packets. Its public byte extent does not
include the private digest. The allocation contains an additional private
40-byte tail holding 32 digest bytes and the snapshot marker, and its actual
mapping is read-only and non-executable. Existing typed-view consumers keep
their exact layout; no field or namespace is silently repurposed.

`digest` copies exactly 32 bytes into independent caller storage. `metadata`
copies the existing 160-byte observations. `record` and `view` borrow immutable
bytes until exclusive release. The owner retains neither the caller's path
storage nor the source file descriptor or its advisory lock. Later file
rewrites or unlinking do not change the existing snapshot. Successful release
invalidates borrowed views while prior digest/metadata copies remain valid.
Unsuccessful release retains the owner for retry under the original contract.

The genuine
[`journal_ingress_pack`](../../src/worker_agent/journal_ingress_pack.md) kernel
accepts this exact public view without a host DTO reconstruction. Qualification
borrows the actual live snapshot pointer directly for complete measurement and
emission. A 64 MiB raw journal may legitimately produce a typed/packed view
larger than 64 MiB; no premature raw-input ceiling is imposed on that output.
Snapshot replacement and mutable editing are separate operations.

## Qualification

The dedicated module has separate native and original-comparison classes.
The default invocation executes both, with no skipped or substituted original
reference:

```sh
bash scripts/project-preflight.sh
python3 -B -m unittest -v hia.tests.test_worker_journal_ingress_snapshot
```

Set `TRNM_JOURNAL_INGRESS_SNAPSHOT_EVIDENCE` to a fresh output directory to retain
the full source interval, native builds, exact original build, raw case streams,
immutable views, packed output, and public-consumer observations. Every child
observation retains the existing 60-second limit. Full execution requires the
repository's pinned HIA toolchain and actual Rust/Cargo 1.95 on PATH.

The native observations cover empty/missing inputs, Unicode blank lines,
CRLF/whitespace-sensitive digests, all ingress fields, nested option masks,
full unsigned timestamps/IDs, first typed-error publication behavior, and raw
admission precedence. The lifetime case rewrites and unlinks its own fixture,
changes the caller's path bytes, and reads the complete still-live immutable
snapshot again. Read-only mappings are observed through the process map; no
invalid write or access to a released owner is attempted.

The full-domain case reads exactly 64 MiB containing 100,000 actual records.
The native owner decodes every record, computes the full raw digest, and
supplies the actual live view to the HIA packer. The observer calls every
public record entry and compares complete packets. This is not a synthetic
container made by repeating one decoded record. Ordinary owned buffers admit
the large result without changing the stock NativeModule fixture limits.

`original.py` extracts the active `IngressSnapshot` declaration and
`load_ingress_snapshot` function unchanged, together with the original complete
raw read/decode functions and concrete DTO declarations. The standalone fixture
uses a projected original lockfile, unchanged pinned packages, exact Serde
features and the original workspace's SHA-256 `asm` profile. Its observational
response adds a 32-byte digest prefix only after the original operation returns.
The comparison checks every original typed field, digest, error phase, and
complete HIA-packed wire. It does not claim to rerun the whole Rust workspace.

Four ordinary C11/C++17 consumers at O0 and O2 use only freshly built products
and valid owned buffers. They compare both full records and digest with values
returned by the actual original operation, check read-only ownership, verify
independent path/file lifetime, and preserve copied digests after release.

These observations do not close allocator/panic/unwind equivalence, independent
historical loader holds, unobserved kernel failures, cross-target support,
whole Worker/Node integration, production activation or Rust retirement.
