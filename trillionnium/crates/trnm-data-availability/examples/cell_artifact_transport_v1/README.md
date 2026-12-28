# Bounded ordinary artifact transport

`cell_artifact_transport_v1` is a Linux example that transports one externally
provided file through the existing CellStore and BEP52 storage interfaces. The
five Rust files were tested on parent
`05b0288fe6828e244987f2c9b496f47d78d0f8e2`, following R9
`e4f30e9dbdc6ad92d60bafd1371258fe95565d72`. It changes no storage core,
scheduler, production defaults, workspace dependency, or model selection.

Seven scoped native tests, formatting, strict example Clippy and release build
passed. The separate actual cross-host operation on the retained 598-byte
Hepta file **failed before byte transport**: its one TCP connection timed out.
The complete receiver cache, independent offline readback and new native Hepta
decoder invocation therefore remain unqualified. The old dense-transfer failure
and ended zero-payload diagnostic retain their own unchanged records.

## Command interface and limits

The compiled example exposes these explicit commands:

```text
cell_artifact_transport_v1 prepare INPUT_FILE ARTIFACT_SHA256 ARTIFACT_BYTES NEW_SOURCE_ROOT
cell_artifact_transport_v1 serve SOURCE_ROOT CONTROL_SHA256 NEW_ENDPOINTS_JSON RUN_ID BIND_IPV4 ALLOWED_PEER_IPV4
cell_artifact_transport_v1 fetch CONTROL_JSON CONTROL_SHA256 ENDPOINTS_JSON ENDPOINTS_SHA256 RUN_ID SOURCE_IPV4 ARTIFACT_SHA256 ARTIFACT_BYTES NEW_DESTINATION_ROOT
cell_artifact_transport_v1 readback CONTROL_JSON CONTROL_SHA256 CACHE_SQLITE ARTIFACT_SHA256 ARTIFACT_BYTES RUN_ID NEW_OUTPUT_ROOT
```

This finite profile accepts one nonempty artifact of at most 16,384 bytes, one
storage chunk, one explicit private/loopback IPv4 endpoint and one connection.
Its peer session permits at most 1 MiB received wire bytes, 1 MiB sent wire bytes
and 256 combined messages. Each command uses its original 360-second operation
deadline and a 10-second per-request bound. Source and receiver in the recorded
host gate each retained the normal runtime's separate 500-second, 2-CPU,
4-GiB process limits and cancellation policy.

The size cap describes this example profile, not a full-model storage limit or
throughput measurement. The standalone seed does not use the separate release
`SourceWorkBudget` CPU meter. Payload, wire, frame, connection and deadline
bounds do not establish an independent CPU-work bound.

`prepare` reads an external regular file using independently supplied length
and digest, creates a new source snapshot, packs it with `CellStoreV1::pack_file`,
and emits canonical manifest and storage-mapping metadata. The original model
bytes are never embedded in Chain source. The caller pins the actual control
file before using it elsewhere. These controller pins describe the test input;
they are not a production learning-owner grant.

The input is checked with `symlink_metadata` before `File::open`, then checked
again through the opened descriptor. Existing directories, symbolic links,
FIFOs and sockets are rejected without opening them. This check does not prevent
concurrent path replacement. Original deadline checks occur before and after
local operations and are passed to existing bounded APIs. They cannot interrupt
a blocked kernel `open`, read, `fsync`, or OS scheduling delay.

`serve` opens the source cache read-only, validates its pinned storage binding,
prepares the existing `CellBep52StorageSeedV2`, and binds one fresh ephemeral
listener. Readiness includes the actual native PID, original operation,
endpoint and independently pinned metadata. It accepts only the declared peer
IP and serves one connection with the original peer owner. It never renews that
owner's budget or deadline.

`fetch` checks the caller's independent artifact, control and endpoint pins
before creating a new cache. Both initial manifest and chunk row counts must be
zero. It uses `fetch_cell_bep52_storage_v2` once with the original bounded owner.
On success it requires one new chunk, the exact declared payload length, zero
cached references and the declared supplier. It closes and reopens the cache
read-only, verifies the original binding, materializes a new output and checks
all bytes under the same original deadline. A later error does not roll back
previously committed cache rows or created output files.

On failure the example preserves the original operation, owner deadline, wire
counters, peer refusals and current phase, then returns the same error. Reporting
is best effort and cannot replace the original failure. There is no second
connection or silent local fallback. A separate `readback` command opens only a
complete local receiver cache and has no network endpoint. It cannot repair an
incomplete transfer or refund earlier charges.

## Native functional evidence

Original runtime job `1a29c5cc6b6-d253-82ba` completed with exit 0 and durable,
complete output. Its seven tests exercise:

- Actual external-file loopback transport, read-only reopen and independent
  offline materialization of all bytes.
- Independent input and payload pins rejected before output creation.
- Wrong endpoint identity rejected before cache creation or connection.
- A real closed peer with exactly one attempt, original deadline and original
  typed error, including a failing observation sink.
- Expired original deadlines without publishing endpoints or receiver output.
- Incomplete offline data without a network fallback or output.
- Non-regular input paths, with a nonblocking guard around the FIFO regression.

The exact ordinary target commands, from `trillionnium/`, were:

```text
cargo test --release --locked --offline -p trnm-data-availability --example cell_artifact_transport_v1 -- --test-threads=1
cargo clippy --release --locked --offline -p trnm-data-availability --example cell_artifact_transport_v1 -- -D warnings
cargo build --release --locked --offline -p trnm-data-availability --example cell_artifact_transport_v1
```

The qualified x86-64 Linux ELF is 3,624,552 bytes with SHA-256
`24007d35cd33d3e14a7810305e697d84c5027c1093548e4e9e6d49bee9376d3e`.
An identical copied executable passed its actual `--help` call on ROG before
the source window began. The build used an independent target directory and a
296,640,640-byte read-only source dependency-cache copy. The local shared Git
object-store chain is explicitly recorded and is not a self-contained clone;
unavailable historical blob contents were not audited. No broad mixed CI or
benchmark was executed by these target commands.

See the [native gates](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/ee45226c49be97dd7b802f1d2f9847ae43c3d402/evidence/chain-single-artifact-transport-20261221-518996/native-functional-gates.json)
and [source identity](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/ee45226c49be97dd7b802f1d2f9847ae43c3d402/evidence/chain-single-artifact-transport-20261221-518996/source-identity.json).

## Original actual cross-host attempt: negative result

The original operation on a retained, controlled 598-byte artifact
completed source preparation but failed before transferring bytes. There
was one actual connection attempt and one refusal; the receiver retained
one manifest, zero chunks and no received file. Both original native
processes exited with status 1, without runtime cancellation or timeout.
No offline-success gate or new Hepta decoder ran. The specific packet-path
cause was not established, and the network/policy boundary remained unchanged.

The exact endpoints, original process IDs, raw logs, source/receiver
counters and complete diagnostic timeline remain in the
[original historical README](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/ee45226c49be97dd7b802f1d2f9847ae43c3d402/trillionnium/crates/trnm-data-availability/examples/cell_artifact_transport_v1/README.md)
and its original evidence. They are not reintroduced into the maintained
checkout or treated as a new actual-host run. This finite negative attempt
was not an R9 performance cohort.

## Model boundary

The separately published Hepta native decoder at
`3ba72be2108093fa1d33b2f3f7b35ea99f5898cf` accepts an explicit artifact path and
independent digest. Its existing local historical-file acceptance is separate
from this failed transfer. Only a successful new `received.bin` could be used for
a new decoder observation, so none was substituted here.

Even a future complete byte transfer and JSON decode would not establish a
current learning-owner authorization, tensor execution, model quality,
distributed Cell composition, a complete CTS1 model release, public availability,
training evolution, consensus, throughput or adoption. This example publishes
the tested ordinary interfaces and the actual failed host result.


## Retained source and historical qualification

This method document retains the original bounded research scope from
`ee45226c49be97dd7b802f1d2f9847ae43c3d402`. The maintained ordinary source still contains its
explicit storage API or example owner, with separately reviewed current
source and functional gates. Any quoted original performance, resource or
host observation remains tied to its original source, binary, inputs, and
host; it is not newly executed, inherited as a current qualification,
or promoted to production authority. The original raw observations are
retained only through their historical source identity.
The original actual two-host attempt was negative and remains negative in
this source restoration; local functional controls do not establish
cross-host success or throughput.
