# Explicit partial BEP52 release sources V1

Status: opt-in candidate component. This document describes the source API and
its ordinary consumer observation. It grants no production, consensus, model
quality, public-swarm or durable-availability qualification.

## Independent content plan and local piece selection

[`CellBep52ReleasePartialSourceSessionV1`](../../../../trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release/source/partial.rs)
consumes an existing `CellBep52ReleaseSourceSessionV1`. The complete TCV1 release,
every original TCM1 manifest, loader context and CBM2/infohash mapping remain
bound by the original independently supplied `CellBep52ReleasePlanV2`
commitment. A peer announcement, magnet or caller-selected location is not that
independent pin. The API does not establish publisher authority or CURRENT/FinalUse.

The fresh local API profile is
`cell-bep52-release-partial-source-work-budget-v1`. Existing wire messages,
stored schemas, complete-seed API and numeric profiles are unchanged. In
particular, the complete V2 release remains bounded by 16 GiB and 4,096 original
chunks across all members; the separate 64 GiB single-Cell bound does not enlarge
that complete-release operation.

`CellBep52PartialMemberV1` supplies the canonical member index and a nonempty,
strictly increasing list of original storage-piece indices. Each selected piece
is an entire original TCM1 chunk, at most 4 MiB, with BEP52's 16 KiB transport
leaves. This API does not publish incomplete chunks or serve arbitrary byte
fragments as complete pieces.

After checking the current plan/context, the source charges the accepted
connection before loading payload bytes. It reads every selected actual local
chunk under the inherited source-work owner and checks both its ordinary TCM1
SHA-256 and BEP52 subtree. Its bitfield advertises exactly that selected set.
Unselected payload requests and leaf-hash requests requiring unheld real pieces
are refused. Independently pinned piece-layer hashes, ancestors and legitimate
zero padding can be served without claiming their payload is locally held.

Each newly served source piece is read and verified again. Only one original
chunk plus its small Merkle tree is retained by a serving connection. The
[private partial preparation type](../../../../trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/partial.rs)
and shared wire view are distinct from the public complete-seed type. The
existing FullSeed constructor still requires a complete source readback.

## One resource owner and finite availability observations

Wrapping the existing source consumes it without resetting operation identity,
absolute deadline, cancellation/refusal state, network counters or source read,
hash and CPU reservations. Calls for later members and failures retain spent
allowances. Read/hash credits are conservative resource reservations, not
measured physical disk I/O, token fees or storage payments. Thread CPU checks
are cooperative, currently Linux-only, and are not OS hard preemption.

Availability means the selected pieces were actually read back for that
connection. It is not a lifetime custody guarantee, an atomic snapshot of a
mutable external database, a repair contract or an independence claim.
Concurrent external cache changes can make a later load fail; the source then
returns an error rather than sending unchecked payload. Caller-owned listeners,
accept scheduling and service-wide admission remain separate obligations.

## Complete consumer and normal observation

The consumer is unchanged: complete original chunks pass TCM1/BEP52 checks before
CAS, ordered member payloads are checked, and the complete-release owner retains
its full readback budget. Typed use still requires the complete model/environment,
tensor contract and composition rules through CTS1 admission and `with_local`.

The [`partial_release_observer`](../../../../trillionnium/crates/trnm-data-availability/examples/partial_release_observer.rs)
example fixes three cohorts and two tensor sizes: 8 MiB + 252 bytes and
16 MiB + 252 bytes. Each is a complete four-member release. Two real SQLite
sources hold complementary alternating pieces of the same tensor; producer
full-CAS/raw files are removed before serving. Both suppliers contribute at
least 4 MiB. The source partition and persistent owner checks are in
[`sources.rs`](../../../../trillionnium/crates/trnm-data-availability/examples/partial_release_observer/sources.rs).
All six cases and twelve cold/warm phases, including failures, remain in the
declared denominator.

For complete-release payload bytes `B` and original chunk references `C`, the
observer fixes the following finite allowances. These are observation settings,
not changes to the source API's upper bounds.

| Setting | Fixed observation allowance |
|---|---|
| Tensor suppliers / per-peer request window | 2 / 16 |
| Original case deadline / request timeout | 120 seconds / 10 seconds |
| Connections per owner | Four members + one additional tensor supplier = 5 |
| Received and sent wire bytes, each direction | `2 * B + 1 MiB` |
| Messages per owner | 100,000 |
| Consumer complete readback | 2 attempts, `2 * B` bytes, `2 * C` references |
| Source chunk loads | `4 * C` |
| Source reserved read / hash bytes | `8 * C * 4 MiB` / `32 * C * 4 MiB` |
| Source thread CPU | 30 seconds |

The example asserts preservation of source operation/deadline/cancellation-handle
identity and inherited counters. Source charges and CPU scopes accumulate across
members; conversion to Partial does not provide a new allowance.

Cold means an empty consumer CAS; source pages are warm from creation. After the
cold phase, every source thread is joined and its listener closed before the
same consumer owner enters warm use. Warm requires no additional connections or
wire bytes and creates a fresh resident pool.

The complete snapshot is fixed before transfer. Actual composition/environment
bytes and every typed F32 element are checked. The simple computation
`y[i] = 2 * x[i] + 1` is compared bit-for-bit with an independent integer
reference `2*i+1`; all values are exactly representable below 2^24 and complete
output digests must agree. An external integer-to-little-endian-F32 Python
reference can independently reproduce all input and output digests without
reading the Rust output or source CAS. This demonstrates ordinary
data/loader/compute continuity, not a real-model forward pass or learning improvement.

### Timing interpretation

| Field | Meaning |
|---|---|
| `wall_ns` | Complete phase duration, including acquisition, full-release readback, admission and computation |
| `details.acquisition_ns` | Cumulative time from phase start until all member fetches finish; fetch itself includes each member's complete readback |
| `details.complete_readback_ns` | Cumulative time from the same phase start through the additional complete-release readback |
| `typed_computation.admission_ns` | Cumulative time from typed computation start through CTS1 admission |
| `typed_computation.admission_and_compute_ns` | Cumulative time from that same typed computation start through all element checks and digests |

The two cumulative readback milestones must not be added together; their
difference isolates the additional release readback interval. The two typed
milestones also must not be added together. Acquisition is not pure transfer
time. End-to-end verified-byte goodput divides complete release bytes by
`wall_ns`; it includes verification and computation. In the warm phase its
numerator is still the complete verified release, although downloaded bytes are
zero: that rate describes local revalidation/computation, not network throughput.
Neither rate measures chain TPS or WAN capacity.
Fixture construction, partitioning and source/listener startup are outside
`wall_ns`; source preparation performed while serving the cold requests is inside
it. Joining sources between cold and warm is also outside the individual phase
durations.

## Focused ordinary controls

The two new [unit methods](../../../../trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/partial/tests.rs)
check selected complete pieces without loading absent neighbors, and compare
pinned piece-layer/held-leaf/ancestor bytes exactly while refusing an unheld
leaf request. The example method executes the complete complementary-source
consumer and all typed outputs. From repository root, the exact selections are:

```sh
cargo test --locked --release --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --lib cell::bep52_storage::peer::partial::tests::partial_source_checks_selected_complete_pieces_without_loading_absent_neighbors -- --exact --test-threads=1
cargo test --locked --release --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --lib cell::bep52_storage::peer::partial::tests::partial_source_serves_pinned_piece_layer_but_refuses_unheld_leaf_hashes -- --exact --test-threads=1
cargo test --locked --release --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --example partial_release_observer complementary_partial_sources_complete_release_and_all_typed_outputs -- --exact --test-threads=1
cargo run --locked --release --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --example partial_release_observer
```

Three test methods and the separately run six-case/twelve-phase observer retain
different denominators. Rerunning the observer does not create additional methods
or an independent deployment. Exact native source and evidence identities belong
in the [sole development plan](../../TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)
and its accompanying observation record.
The [retained native observation](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/728e813b9900dedf448ed0be2a083cc34afbb70d/evidence/cell-bep52-partial-source-20261214-9e03/README.md)
records the frozen candidate, earlier environment failures, ordinary matrix and
two separately selected existing complete-source controls. Those controls do not
enlarge the new-method or observer denominator.

The example runs in one process over loopback. Public BEP5 discovery, automatic
peer dialing, NAT traversal, long-lived seeding/repair, independently operated
hosts, third-party partial-source interoperability, global admission and model
quality remain separate unqualified obligations. The new API does not connect
the legacy V1 DHT helper to V2 storage bindings or create a public swarm.


## Retained source and historical qualification

This method document retains the original bounded research scope from
`728e813b9900dedf448ed0be2a083cc34afbb70d`. The maintained ordinary source still contains its
explicit storage API or example owner, with separately reviewed current
source and functional gates. Any quoted original performance, resource or
host observation remains tied to its original source, binary, inputs, and
host; it is not newly executed, inherited as a current qualification,
or promoted to production authority. The original raw observations are
retained only through their historical source identity.
