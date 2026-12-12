# Native PQ V1 current-release predicate

[`pq_current_release.hepta`](pq_current_release.hepta) implements the complete
read-only `PqReleaseAuthorityV1::check_current` predicate from the original
[`pq_release.rs`](../../../trillionnium/crates/trnm-release-bundle/src/pq_release.rs).
It covers all four roles and the additional CellActivation dependency on the
current CellManifest. It complements the existing post-callback
[bundle state guard](PQ_BUNDLE_STATE.md), which checks a proposed acceptance.

This unit receives immutable field projections. A zero result establishes only
that those supplied values satisfy the original current-use predicate. It does
not authenticate the snapshot, checkpoint channel, clock, initial root,
signatures or installed artifact, and it grants no execution capability. A real
owner must obtain the snapshot from its own accepted state, obtain an
independently fresh expected checkpoint and trusted Unix time, and repeat the
check at its actual use boundary. Persistent owner integration remains open.

## Exact original ordering

After local typed framing, the original checks run in this order:

1. Complete checkpoint equality.
2. Clock floor, then exclusive root expiry.
3. Presence of the selected role, then complete content equality.
4. Current record generation equal to root generation, then exclusive record
   expiry.
5. For CellActivation only, presence of CellManifest and matching complete
   content, root generation and unexpired manifest record.

The query does not update the clock floor or any other owner field. The entire
input, output and scratch buffers remain unchanged on every success and refusal.
No reservation, signature result or replacement state is accepted as input.

## Private typed frame

The sole exported entry is:

```text
f0(input: readbuf, output: mutbuf, scratch: mutbuf) -> u32
```

Input has exactly 368 bytes. All scalar words are little-endian unsigned u64;
digests retain all 32 bytes. This is a local migration ABI, not a stored state or
network schema.

| Offset | Value |
| ---: | --- |
| 0 | Eight-byte magic `RLCUR001` |
| 8 | Requested role: NodeSoftware 1, ProtocolConfiguration 2, CellManifest 3, CellActivation 4 |
| 16 | Independently observed owner time |
| 24 | Snapshot clock floor |
| 32, 40 | Snapshot root generation and exclusive expiry |
| 48 | Snapshot checkpoint, 32 bytes |
| 80 | Independently supplied expected checkpoint, 32 bytes |
| 112 | Requested content, 32 bytes |
| 144, 200, 256, 312 | Four 56-byte optional current records in role order |

Each current record contains presence u64, content[32], root generation u64 and
exclusive expiry u64. Presence is exactly 0 or 1. All 48 following bytes must be
zero when absent. Every slot is checked for this local typed representation,
including slots not used by the requested role. An absent record is distinct
from a present zero content digest.

The original method does not revalidate root construction or the history that
produced these fields. The native predicate therefore does not invent extra
zero-digest, zero-generation or record-expiry-versus-root-expiry restrictions.
Such projections do not prove that a real accepted state can produce them.

| Return | Meaning |
| ---: | --- |
| 0 | Original current-use predicate passes for the supplied projection |
| 100 | Malformed local extent, magic, role or optional-record encoding |
| 202 | `ClockRollback` |
| 203 | `Expired` |
| 204 | `WrongAuthority` |
| 205 | `CheckpointConflict` |
| 209 | `NotCurrent` |
| 210 | `UnpublishedActivation` |

Output and scratch may be empty. The native code performs no writes or
allocations and never calls an external verifier.

## Differential verification

Run project preflight and use the repository-pinned HIA and Rust toolchains:

```sh
bash scripts/project-preflight.sh
python3 -B -m unittest -v hia.tests.test_release_pq_current
```

The independent Rust comparator compiles the complete unchanged original
`check_current` method and original role, current-record and error definitions.
Its method body is SHA-256 bound before compilation. The separate adapter only
constructs immutable original typed fields, invokes that method and maps its
returned error; it contains no duplicate policy implementation. The adapter
also compares every projected owner field before and after each query. It is
a predicate differential, not a signature/admission or complete-crate test.

Both native emitters are exercised against original results for all roles,
compound failure precedence, every bit of the checkpoint and selected content
digests, every bit of the activation manifest content, deterministic random
snapshots and full unsigned time/generation boundaries. Local frame tests cover
every truncated extent, trailing data, each magic byte, invalid roles and
presence words, and every noncanonical absent-record byte. Empty and nonempty
output/scratch canaries must be preserved in full.

## Complete original owner histories

The separate
[`qualify_release_current_original.py`](../../tools/qualify_release_current_original.py)
gate compiles the complete original `trnm-release-bundle` library with its
unchanged default-feature test profile. A test-only child is appended to a
copied `pq_release/tests.rs`; no original production type, method or test body
is replaced. The separate
[`observer`](../../tests/release_pq_current_original_observer.rs) reuses the
original real ML-DSA fixtures and calls actual `bootstrap_pinned`,
`accept_bundle`, `accept`, `rotate_root`, `recover_pinned` and `check_current`
methods.

Ten genuinely signed accepted events exercise four roles, manifest expiry and
replacement, an approved return to historical content, root rotation, journal
recovery and renewed publication under the new key quorum. A rejected old-key
attempt leaves the recovered owner unchanged. The observer exports 885 actual
owner projections and current-use results, including a recovered old owner
checked against an independently retained later checkpoint. Every observation
compares the original root, checkpoint, versions, current records, retained
content history, retired keys, clock floor and event count before and after the
read. Both HIA emitters must agree on every result while preserving all borrowed
bytes.

The gate also executes every pre-existing default-feature M15 unit test. It
retains the actual original executable, Cargo artifact/profile, original source
identities, append-only observer declaration, raw process streams, all query
frames, native binaries and build receipts. It captures the complete original
workspace and its repository configuration/data includes, and checks source
identity again after execution. Build/profile/loader overrides are refused;
the exact original Rust tools are selected from the pinned compiler sysroot.

```sh
bash scripts/project-preflight.sh
env -u RUSTC -u RUSTDOC -u CARGO -u LD_LIBRARY_PATH \
  python3 -B -m hia.tools.qualify_release_current_original \
  --output /new/empty/release-current-evidence \
  --target-dir /external/reusable/release-current-target
```

This additional gate establishes parity with reachable original owner states.
The native side still executes the read-only predicate; it does not make the
native process an integrated persistent Release owner.
