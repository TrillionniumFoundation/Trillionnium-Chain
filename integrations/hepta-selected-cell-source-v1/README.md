# Real selected Hepta source to complete Cell bytes, version 1

> Historical source and dependency profile retained from the donor. Its original lock and evidence describe past pinned sources, not the current Chain dependency graph. Use the [current-source profile](../hepta-selected-cell-current-source-v1/README.md) for the fresh current-source build; the old evidence is not requalified by importing these files.

This is a separate, explicitly selected integration crate. It does not join the
default Chain workspace, change a consensus rule, activate a model, or issue an
effect permit.

## Published durable-Revoke candidate and exact evidence

The current durable-Revoke integration requires the real sibling
`hepta-private-ci` checkout at
[1bce98a6658fda4be816f29649c84c1b386a988e](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1bce98a6658fda4be816f29649c84c1b386a988e).
Its predecessor
[9dbfa1c53902d28910ffc389bf89f13c4b5aab79](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9dbfa1c53902d28910ffc389bf89f13c4b5aab79)
contains the provenance increment. No private implementation is copied into
this public crate. Original workspace inheritance and path dependencies remain intact.

The native source was frozen before these commits were published. This mapping
preserves that execution's identities; publishing the same source does not create
a new test run.

| Object | Exact native source identity | Published identity |
|---|---|---|
| Private source | a324 base plus 16-path effective patch, tree `55c4605599a92c1ba5b6497b963dbd34acb147e1` | private commit `1bce98a6658fda4be816f29649c84c1b386a988e` |
| Public bridge | 7abd base plus seven-path effective patch, tree `7597e6b4e32c5e522740a333f3a2f1889f0ad76e` | public native-source commit `15257e1f429d838a16c1ec73591c7e96fc790909` |
| This documentation | Follow-up description of the frozen sources | Documentation changes do not alter executed Rust source |

The private effective patch SHA-256 is
`54f84859e9201d3673b1cd9f02ffb642d6f39706ec1a8b6b0720f4f7460ec5a7`;
the public effective patch SHA-256 is
`0b73a063ab635fbba84e47ecd97627823d9814f79d178a8abfbe880f338ee227`.
All 7,098 materialized private files and 1,848 materialized public files were
checked before and after the original native commands and remained identical.

The actual original-target run passed **eight private normal/control test
functions and one real public bridge Revoke consumer**, with strict Clippy and
the original formatting workflow. The private test ELF SHA-256 is
`7231a93e00d814bd188b4a9114694ac67903c110257b0078bd114d6ed3a0761c`;
the public test ELF SHA-256 is
`c7b8ce6c44907c60b90e4e7f92c6d195634ab8e41b5b39fb7f4d766c012c2b96`.
These nine functions are separate from both the three migration controls and
the historical 22-function execution below.

The public normal control uses the real owner, publication service, signed
CURRENT, selected-source consumer and original readback budget. It publishes
the Revoke successor, observes the old selected owner close without refunding
its prior budget, then reopens the durable result and checks the exact ACK.
This closes that concrete ordinary publication/readback integration path.

The result does not qualify arbitrary partial final-file writes, power-loss
recovery, recovery after signed-head expiry, authenticated source-frontier
distribution, a durable distributed outbox, FinalUse effect fencing, model
quality, activation or decentralized evolution. The separate Prepared-only
termination candidate is not part of this frozen native cohort. Source-authority
Ed25519 remains classical; this is not an end-to-end post-quantum result.
Overall system qualification remains `HOLD_NO_GO`.

## Retained a324 migration source and validation boundary

The retained migration stage selected unchanged Chain dependency sources at
`7abd83da8f7e26c14de95822d0d9e5e6e8a72fe2` and the real Hepta workspace at
`a3246fc5f208441da844f5bafaddc2fd0cbc9c09`. The actual Hepta workspace now uses
Ed25519 3.0.0 and no longer contains its former curve25519-dalek 4.1.3 patch
directory. This crate removes that absent path patch and selects the matching
3.0.0 fixture signer. Its Rust 1.96.0 toolchain file and package MSRV prevent an
implicit build under the default Chain toolchain.

For that migration stage, unchanged Hepta source is the sibling `hepta-private-ci` beside the
Chain checkout. Do not copy its implementation into this public integration
crate or replace its workspace inheritance with local fallback manifests. Bind
the actual dependency files and Cargo lock to the selected source before each
native run. `chain_source` identifies the unchanged dependency baseline, while
the integration candidate's own source identity is recorded by that fresh run.

The new `current_source` test publishes through the actual Hepta owner, drops
the publisher and its in-memory registry, reopens the durable CURRENT reader,
and uses the original selected-source owner for complete original-byte readback.
The existing normal nine-member TCP and legitimate Register-head-advance
controls can be rerun against this same selected source. These are local normal
operation and contract controls. They do not implement artifact Revoke, ordinary
model adoption, model efficacy or FinalUse.

**This migration stage has separate native evidence for three normal controls:**
`published_source_reopens_after_writer_drop_and_reads_original_content`,
`nine_real_tcp_members_reach_complete_readback_and_exact_sealed_fds`, and
`legitimate_unrelated_register_head_advance_is_strictly_terminal`.
They ran under the actual Rust 1.96.0 toolchain and 144-package Cargo graph;
strict all-targets Clippy passed. Original full-workspace formatting passed
after missing original Rust modules were recovered. Earlier failed runs remain
retained. These three controls are separate from the historical 22-function
execution and the later private eight plus public one Revoke cohort.

The 144-package lock SHA-256 is
`25f046dfb2ea12748420acf323b011161ba930592f6afc3f52c26a6fcadc2cfe`.
The historical `check_hepta_source_native.py` compares the old execution's exact
files; changed manifests, locks and sources must not acquire that old qualification.

## Retained historical native evidence

The original candidate passed 22 Linux integration contract tests, strict Clippy
and formatting checks under installed Rust 1.96.0 on 2026-12-10. Its historical
combined lock and [execution readback](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/c8cdaf300e5d690c890e6811e90ad783f03c8763/evidence/system-audit-20261209-a04f/phase7/hepta-source-native/RUN_READBACK_ZH.md)
retains the first compile failure, the second Clippy failure and the third complete
pass. This is fixture-based source and complete-byte contract evidence; it grants
no model efficacy, distributed consensus, FinalUse or production qualification.

That historical baseline is Chain `da605300b1c8c6810b27805236e3aedb00a3c519` and Hepta
`7b19b2269f57776d464d0f5364dd601a2765ba2b`. Both repositories were publicly
accessible at the fixed audit observation. The harness packages only required,
unchanged dependency blobs and source metadata, with their Git blob identity,
SHA-256 and length. It does not copy Git credentials, tokens or repository
history. The required Hepta projection is the sibling `hepta-private-ci` beside
the Chain checkout. It stays outside this integration workspace, retaining its
original workspace manifest, inherited edition/version/license/lints and exact
dependency source bytes. It is not a substitute crate or an invented workspace.

## Actual public API path

`SelectedCellSourceOwnerV1::new` accepts a complete V3 plan and immutable loader
contexts. It does **no CURRENT, descriptor, cache or peer I/O**. It retains the
original absolute `Instant` deadline supplied in the V3 release limits. The
caller then makes exactly one `admit_source` attempt on this same object:

1. Reserve a CURRENT-call slot before the concrete
   `ArtifactOwnerCurrentReaderV1::open_existing` call. That call itself discovers
   CURRENT, so it is included in the ledger.
2. Reserve another slot and read the actual signed CURRENT registry. The real
   `ArtifactSelectionVerifierV1` checks the independently signed selection.
3. Pass actual snapshot and descriptor `File` objects to Hepta's original
   `load_selected_candidate`; its original whole-payload length and SHA-256
   validation remains in force.
4. Reserve a third CURRENT call and require the exact same receipt, head,
   witness and trust. `with_current_result` only runs the bounded descriptor
   decoder. It accepts no caller-supplied effect or model callback.
5. Compare all descriptor fields with the actual full plan and create the
   **first and only** V3 session with the pin decoded from those selected bytes.
   The original absolute deadline is passed unchanged, after source loading.

Each member acquisition, complete cache scan and pair of sealed objects receives
fresh CURRENT checks before and after the original V3 operation. A successful
inner scan can therefore be charged but not returned if the post-check fails.
The source usage records returned results separately from the original V3
completed-work counters. A source failure closes both this source owner and the
real Hepta cached consumer, and signals the original V3 cancellation handle.
Repairing files, clearing an observed cancel flag, or retrying admission cannot
restore the same owner.

The wrapper's fields and proof constructors are private. A complete readback
contains the actual V3 readback plus a private per-owner `Arc` identity. Two
objects with identical public operation IDs, roots, keys and observations cannot
exchange these tokens. The sealed result retains the exact original model and
environment objects; file reads use their actual immutable descriptors.

## Descriptor and budget contract

The new explicit profile is `trnm-hepta-selected-cell-source-v1`. The source
artifact must be `ExternalAdapter` with the profile digest in its existing
signed compatibility field. Existing `Model` or `Parameters` payloads are not
reinterpreted. The exact fixed binary format commits to the complete V3,
transport, TCV2 and version roots, model-root and closure identities, environment
closure, both loader profiles, both generations, a bounded member count and an
explicit digest mapping profile. Unknown namespace/profile, truncation, trailing
data, zero roots and invalid bounded fields are refused. There is no
self-referential descriptor digest.

The Hepta descriptor artifact's generation, CURRENT witness generation and the
Cell model/environment generations are independent counters in distinct domains.
Each is verified in its own signed or committed structure. This profile imposes
no equality between them and does not translate one counter into another. The
prepared real positive control uses artifact generation 7, CURRENT generation 3,
model generation 2 and environment generation 1. A separately published, validly
signed payload that changes only its claimed Cell generation must still fail
the comparison with the actual full plan.

`SelectedCellSourceLimitsV1::new` admits 3–8,192 concrete reader calls, cumulatively
reserved before I/O and never refunded. `for_release` uses checked arithmetic to
offer `3 + 2 × (member attempts + readback attempts + proposed sealed attempts)`.
This is a finite call budget, not a statement that each invocation performs one
filesystem read. The Hepta reader can rescan CURRENT and durable checkpoints
internally. The original V3 member, network and readback budgets remain separate
and unchanged; this wrapper exposes no session reset or session extraction.

Strict same-head behavior intentionally terminates on an unrelated legitimate
registration as well as on a relevant change. Supporting monotone extensions
while preserving eligibility would require a separately reviewed policy version.

## Trust, time and authority boundaries

The host must independently authenticate the initial owner and selector trust
configuration, required signed head/floor, paths and file-opening policy. These
are trust inputs, not self-authenticating peer declarations. The bridge uses
actual host `SystemTime` for Hepta signature windows and rejects observed
backward movement between its samples. The host clock and filesystem remain
trusted: a consistently false clock is not detectable by comparing its own
samples. The absolute `Instant` deadline is monotonic, but synchronous local
filesystem I/O cannot be preempted by a user-space check. Checks before and after
I/O must not be described as a hard I/O timeout or a CPU/RAM quota.

The scheduled signer-revocation test uses `revoked_at` configured **before**
admission and waits for the real host clock to reach it. This is not dynamic
trust-distribution evidence and not artifact or dataset revocation.

Public observations and even a verified sealed pair describe completed
point-in-time source checks. A result may outlive this owner; it does not carry
continuing CURRENT validity, FinalUse permission, a withdrawal fence or a model
execution grant. The last CURRENT check can race a subsequent publication.
Nothing in this crate accepts or produces `runtime.codex.turn_start` authorization.
The concrete public APIs used here provide read-only loading; actual inference,
effects, resource custody, once-only effect delivery and reclamation remain with
their real owners. Source roots do not make the existing Ed25519/SHA-256 source
authority chain post-quantum secure.

## Revoke gap recorded at the unchanged a324 source

At the unchanged a324 source, **actual dataset/artifact Revoke publication to
signed CURRENT and closure of the old bridge was OPEN**. Register head advance
and scheduled signer revocation do not satisfy that condition. The separate
published extension and limited native result above supersede this gap only
for their exact normal transaction.

At the fixed Hepta source, `prepare_dataset_revocation` returns a candidate
registry successor. The ordinary publication transaction requires its final
new event to be Register with the exact original predecessor. The service's
`install_withdrawal_frontier` updates its own in-memory frontier; it is not a
durable signed CURRENT publication. This crate does not copy private checkpoint
codecs, delete that transaction check, or claim a prepared successor is current.

A minimal upstream implementation needs a new revocation-publication transaction
namespace and version, host-authenticated source notice and scope, exact expected
head/CAS under the actual owner fence, a complete validated Revoke-only successor,
durable snapshot plus signed witness/head, monotone floor and CURRENT publication,
crash reconciliation and exact same-ID replay/conflict rules. The original reader
must reopen that durable result successfully. That transaction still cannot close
FinalUse: effect issuance and revocation need a shared authoritative ordering and
an enforced fence at the actual effect recipient. The private extension described above supplies the ordinary durable transaction
without treating a bool-returning authority as publication evidence. Broader
recovery, authenticated distribution and effect-ordering obligations remain open.

## Retained historical build inputs and checks

The historical Hepta learning-artifacts crate depends on its real types crate and
Ed25519 2.2.0; types uses SHA-256. Its workspace patched curve25519-dalek 4.1.3 to
repository source, so that historical integration repeated the **exact path patch**
at its own root. Removing it from that old source combination would have
substituted a different cryptographic implementation. That historical graph kept
Chain's Ed25519 3.x/curve25519 5.x as separate dependencies.
Other upstream patches that are not on this graph are not imported wholesale.

The first real offline prepare retained an actual Cargo manifest failure: placing
these dependencies inside this integration workspace made them automatic members
and attempted to inherit this root's absent `workspace.package.edition`. The new
projection moves the unchanged Hepta tree outside the integration workspace;
only this crate's three dependency/patch paths change. The actual preparation
records `cargo locate-project --workspace` outputs and resolved manifest paths.
The later native pass is recorded separately. No upstream manifest inheritance
field was replaced with a local fallback.

The Hepta source records Rust 1.96.0. The executed runner discovered and hashed
the installed 1.96.0 toolchain before compilation and checked the same executable
bytes afterward. It did not fall back to 1.95 or download a toolchain. Cargo
normally extended the unchanged upstream Chain lock seed and produced the included
154-package combined lock. All 147 registry tuples and checksums belong to the
reviewed upstream allowlist; the seven path packages use the actual source roots.
The Linux metadata graph contains 106 packages. A fresh empty-lock offline failure
on a yanked serde version is retained; no registry index or yank bit was changed.

The executed native denominator is 22 integration test functions on Linux. These
include a real nine-member TCP transfer, complete original-byte readback, exact
sealed FD reads, independent model/environment-root substitutions, actual payload
corruption, valid signed head advance, scheduled signer revocation, rollback,
source I/O failure/recovery, cross-owner tokens, all-cache and failed retries,
original deadlines and cancellations. One deterministic TCP proxy waits until a
real first chunk is committed at the receiver, publishes a real successor CURRENT,
then releases the rest; the post-check must withhold success while retaining all
transport and member charges. No sleep substitutes for that causal byte witness.

Only the signer-time and expired-deadline controls wait for their specified real
clock boundary. No performance run, cloud model job, external effect or production
gate is included. Prior DA 1,093/17 results are not added to this denominator.

The executed commands used `cargo test --locked --offline --test source_root
--no-run --message-format=json`, then the exact hashed test executable with
`--test-threads=1`, `cargo clippy --locked --offline --all-targets -- -D warnings`,
and `rustfmt --edition 2024 --check src/lib.rs tests/source_root.rs`. The existing
22 test IDs were checked against the binary's own `--list` output. The first
compile found the fixture calling a crate-private manifest constructor; the
fixture now uses the public `CellStoreV1::pack_file` with a real temporary file.
The second strict Clippy run required the equivalent `expect_err` assertion. All
original failed receipts remain available; no upstream API or assertion was
weakened. The unchanged vendored curve25519 4.1.3 emitted 27 compiler warnings;
strict Clippy passed for the selected integration target, not a rewritten vendor
crate or a blanket warning-free claim for every upstream dependency.

On the fixed historical source, `python scripts/ci/check_hepta_source_native.py`
compares that bridge's exact code, Cargo manifests/lock and retained original
execution evidence. The current migration changes those source identities and
does not satisfy the historical correspondence claim. That readback does not compile, execute tests, fetch Hepta,
or establish that another host has those upstream source bytes. For a new native
run, stage the pinned unchanged Hepta workspace as the documented sibling and
verify every dependency blob against the source projection manifest first.

## Retained a324 migration source references

- [Selected Hepta toolchain](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a3246fc5f208441da844f5bafaddc2fd0cbc9c09/codex-rs/rust-toolchain.toml)
- [Selected Hepta workspace](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a3246fc5f208441da844f5bafaddc2fd0cbc9c09/codex-rs/Cargo.toml)
- [Selected CURRENT reader](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a3246fc5f208441da844f5bafaddc2fd0cbc9c09/codex-rs/hepta-learning-artifacts/src/owner_current_reader.rs)
- [Selected publication transaction](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a3246fc5f208441da844f5bafaddc2fd0cbc9c09/codex-rs/hepta-learning-artifacts/src/publication.rs)

## Historical source references

- [Hepta CURRENT reader](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b19b2269f57776d464d0f5364dd601a2765ba2b/codex-rs/hepta-learning-artifacts/src/owner_current_reader.rs)
- [Hepta selection and actual loader](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b19b2269f57776d464d0f5364dd601a2765ba2b/codex-rs/hepta-learning-artifacts/src/selection.rs)
- [Read-only revalidating candidate](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b19b2269f57776d464d0f5364dd601a2765ba2b/codex-rs/hepta-learning-artifacts/src/pinned.rs)
- [Hepta workspace dependency patches](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b19b2269f57776d464d0f5364dd601a2765ba2b/codex-rs/Cargo.toml)
- [Original V3 owner](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/da605300b1c8c6810b27805236e3aedb00a3c519/trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release/content_v3.rs)
