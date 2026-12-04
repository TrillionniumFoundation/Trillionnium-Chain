# Complete native ownership of incremental delta data

This private HIA owner validates and retains complete M13 delta operations,
checks the exact original pure delta header and operation Merkle root, and
projects complete target rows from an immutable base rowset. It removes the
older projection kernels' eight-row and one-megabyte whole-input profiles.
The original protocol limit remains **1,000,000 delta operations** and
100,000,000 source or target rows. A single row retains the original
128-byte namespace, 65,536-byte key, and 16,777,216-byte value bounds.

All ownership lookup, private allocation, copies, ordering, operation hashes,
context and delta commitments, Merkle frontiers, merge decisions, target
commitments, reference counts, and erasure run in the actual native image.
The host transports bytes and controls the process. It cannot provide a
successful verification flag, preselected output row, pointer, root-owner
result, or fixture capability to the native owner.

## Exact authority boundary

A sealed delta handle proves complete private custody and the pure
IncrementalStateDeltaV0 data predicates. It is not an authenticated checkpoint,
VerifiedSourceCheckpointContextV0, finality proof, or application state root.
The header's source and target application roots are claims whose internal
context linkage is checked. They are never promoted to independently
recomputed roots.

Projection returns an independent sealed **target-row data owner**. It checks
both supplied contexts against the same retained header, the actual base count
and target-rows digest, and the complete output count and target-rows digest.
It performs the original ordered data merge while leaving the two application
root-owner boundaries explicitly unimplemented. It does not claim successful
apply_incremental_delta_v0, install a handoff record, or write SQLite/node state.

The active original source still requires external SourceFinalityVerifierV0,
SourceCheckpointContextVerifierV0, and TargetRootBuilderV0 contracts. Its retained
tree does not supply a production M13 finality/context owner or an arbitrary
TargetRow-to-M06 mapping. This component neither restores retired consensus
code nor invents that mapping. Every qualification report keeps finality,
verified checkpoint issuance, application-root recomputation, and original
apply success false.

## Native custody and lifetime

The owner reuses the published state_import_rows private arena and its exact
row functions. Offsets survive actual Linux mremap relocation. Process-scoped
serials identify live owners and never wrap. They remain coupled to their
original process endpoint; they are not cross-caller authentication secrets.

A delta builder owns a private 4,096-byte group, the complete checked 760-byte
header, a 32-level Merkle frontier, and a linked allocation for every complete
operation. Its count, present-operation count, lengths, pointers, and cached
digests cannot be set through the production transport. Every append validates
the original row shape and reserved prefixes, recomputes the original operation
digest from the actual bytes, checks tuple order, and only then retains the row.

Present entries also receive a native canonical export-row digest over those
same private bytes. This is the digest used when a present operation supplies
an output row. No caller can supply that cache. The delta domain has one more
length-framed field and a longer domain than an export row: its maximum
transcript is 20 bytes longer. The native hash path preserves the original
framing and uses the actual full streaming SHA entry points.

Sealing checks the exact expected count and complete delta Merkle root,
consumes the builder serial, and issues a fresh immutable handle. Failed
append or seal leaves the retained group unchanged. Only sealed kinds can
clone; row recovery and delta recovery each require their exact kind. The
dispatcher does not accidentally treat a delta builder as an immutable rowset.

Clones share a checked native reference count. Dropping the last owner zeroes
and frees its entire linked row chain and private group. Orderly close releases
all remaining groups and verifies erasure of the allocated arena. Abrupt
process termination is not a claim of forensic erasure.

## Complete merge and refusal behavior

Projection accepts one sealed target-row owner and one sealed delta owner.
Both remain live and unchanged. It compares the complete supplied context
pair before base count/digest checks. It bounds the claimed output count by
the actual base count plus the actual number of present operations.

The first native pass walks the complete ordered inputs, determines actual
output count and allocation needs, and reserves from those actual bytes.
An absent delete adds no row, including when its key never existed. A matching
base key is consumed. A present empty value remains a row. Replacing a value
with identical bytes is valid, even though delta derivation would normally
omit that operation.

The second native pass deep-copies the same selected complete rows into a
fresh private group and computes the original row Merkle root, ordered-rows
digest, and target-rows digest. It verifies the actual target digest before
issuing an owner. A digest mismatch releases every temporary row/group and
leaves both input owners intact. A rejected count cannot drive an allocation
based on an untrusted declared target size.

The source and target row Merkle roots computed here are data commitments.
They are distinct from the missing canonical application root. The native
image does not return the execution adapter's application-root dispatch.

The numeric protocol bounds do not promise physical RAM for every theoretical
maximum rowset. Real kernel allocation failures terminate without a successful
result. They are separate from original semantic row or operation bounds.

## ABI

[abi.json](abi.json) defines the exact command frame and statuses.
The existing sealed ELF transport is reused. Ordinary row commands retain
their published formats. New commands are:

| Opcode | Operation | Result |
|---|---|---|
| 10 | Begin delta with the complete typed header | Mutable private delta builder |
| 11 | Append one complete checked operation | Actual new operation count |
| 12 | Seal exact count and actual delta Merkle root | Fresh immutable delta owner |
| 13 | Read delta metadata and complete retained header | 832-byte value result |
| 14 | Recover one complete immutable operation | Exact full row and checked digest |
| 15 | Project untrusted complete target data | Independent immutable target-row owner |

Command 5 clones only sealed row or delta kinds. Command 8 drops any live
owner. Command 26 performs complete release and native erasure checks.
Malformed private transport does not correspond to an original typed Rust
value. Those errors remain distinct from original protocol refusals.

## Original differential and physical qualification

Run with the repository's pinned compiler and Rust environment:

    PYTHONDONTWRITEBYTECODE=1 python -m hia.platform.state_import_delta.qualify \
      --output /absolute/new/output-directory

The qualifier captures the complete original active M13 source unchanged and
appends the visible Rust adapter. The actual private delta validator, canonical
digest functions, Merkle function, and public apply_incremental_delta_v0 execute
from that captured source with its locked dependencies.

The reference-only root observer computes a disclosed deterministic fixture
root at the first application boundary. At the second boundary it records
every actual target row's commitments and explicit samples, then deliberately
refuses. This exposes the original merge and refusal sequence without claiming
a native application-root owner or using a fixture as production authority.

The suite checks odd/even roots, all original context/header/operation/order/root
refusal stages, full binary tuple order, all seven reserved prefixes, exact
None versus empty-value behavior, absent deletes, unchanged present operations,
real maximum namespace/key/value bytes and maximum-plus-one rejection.
Original typed vectors are actually allocated at 1,000,000 and 1,000,001 entries
to verify the protocol count boundary.

A separate full run streams **1,000,000 actual valid operations**, seals their
complete Merkle root, and retains **1,000,000 complete target rows**. The native
count and all three full target commitments are compared with the unchanged
original. Every actual pipe input/output and command observation is retained.
The child keeps the existing 240-second budget; there is no reduced-count
qualification mode or raised runtime/compiler limit.

Further controls exercise exact kind/lifecycle barriers, input destruction,
builder consumption, immutable cloning, data recovery after both projection
inputs are released, malformed frames, false large target counts, repeated
post-materialization digest refusal cleanup, actual private arena relocation,
guarded native serial/sequence exhaustion, and orderly full erasure.

A real strace fault injects ENOMEM into the private arena's actual mremap after
small frames have filled retained custody. It must naturally emit FAIL72 and
exit 72 without a cleanup signal or issued success. Fault draining, termination,
and reaping share one three-second deadline. The separately labeled real-child
controller regression covers a synthetic scheduling jump beyond that deadline;
it is not represented as a native runtime observation.

Source files and pinned compiler bytes are checked before and after the full
run. A native build or smoke result alone is not qualification. Retained failed
attempts remain evidence and are not reclassified as passing observations.
