# Bounded ordinary artifact transport

`cell_artifact_transport_v1` is a Linux example that transports one externally
provided file through the existing CellStore and BEP52 storage interfaces. The
five Rust files were tested on parent
`05b0288fe6828e244987f2c9b496f47d78d0f8e2`, following R9
`e4f30e9dbdc6ad92d60bafd1371258fe95565d72`. It changes no storage core,
scheduler, production defaults, workspace dependency, or model selection.

Seven scoped native tests, formatting, strict example Clippy and release build
passed. The separate actual AI395-to-ROG operation on the retained 598-byte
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

See the [native gates](../../../../../evidence/chain-single-artifact-transport-20261221-518996/native-functional-gates.json)
and [source identity](../../../../../evidence/chain-single-artifact-transport-20261221-518996/source-identity.json).

## Actual retained Hepta artifact: negative result

The external input was the historical controlled 598-byte canonical JSON file,
SHA-256
`f7bd8376a89a7398a7e7c392f2f357d4c15681e8bb8e2d6fac397c79c2a0d7e0`.
It is distinct from the 597-byte `HEPTACH1` format. Native source preparation
passed with control pin
`941a9709c9e6e7a2890c074fe4d4d58cdc71030185e38db4a55a259ba624755d`,
one manifest and one original chunk. Only control and endpoint metadata went to
the receiver through the controller channel.

The frozen operation was `chain-real-head-598b-v1-518996`. Source runtime
`1a29c7406a9-d253-854e` announced actual native PID 1977215 and
`10.77.0.2:46521`. Only after that readiness was observed did the controller
launch receiver `1a29c751483-d253-856f`, native PID 1756227. After observing the
actual receiver-start event, a single read-only source observation
`1a29c753bb0-d253-8577` confirmed the same source PID/start identity, argv,
cgroup, owned listener and original local deadline. The conservative remaining
source deadline was 285,207,256,904 ns. This satisfies the preregistered causal
window case A without comparing unsynchronized host wall clocks.

The receiver retained the original refusal `cell I/O: connection timed out` for
that exact endpoint. Counters were one connection attempt, one refusal, zero
received bytes, zero sent bytes and zero completed fetches. Its original
operation and deadline were retained. The source accepted no connection and
naturally reached its original deadline in the accept phase. Both actual native
exits were 1; both runtime outputs were complete and durable, with neither
runtime cancellation nor runtime timeout.

The receiver began with zero manifests/chunks. The final read-only census found
one committed manifest, zero chunks and no `received.bin`. No offline gate or
new native Hepta decoder call ran. Both original native/controller PIDs and
original process groups were absent in the final task-scoped census.

Authorized read-only observations found both configured interfaces UP/LOWER_UP,
the expected local route and source address, and matching STALE neighbor entries.
On each host, the observation process shared the original recorded network
namespace. The source unit was still active when observed. Readable ancestor
slice Allow/Deny properties were empty, but the receiver's original unit had
already unloaded: its `not-found` defaults are not original policy evidence.
No explicit access-control denial was observed. The exact packet-path cause
remains unresolved; these facts do not prove absence of host/network policy.

The receiver's first `/proc` cmdline capture was empty. Its exact controller
`Popen` argv and actual native start/failure events are retained rather than
claiming an independent complete OS argv read. The original read-only collector's
`opens_network_socket=false` label means no TCP/UDP connection attempt; the
retained `ip` commands may use AF_NETLINK control sockets. Original parameter
errors querying `-.slice` and the separate corrected read-only queries are both
preserved. No route, firewall, namespace, authentication or service policy was
changed, and there was no retry or alternate-port workaround.

See the [complete negative-result fields and native streams](../../../../../evidence/chain-single-artifact-transport-20261221-518996/actual-twohost-negative.json).
The receiver/source raw archive identities are included there. An R9 performance
cohort was not running during this finite functional operation.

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
