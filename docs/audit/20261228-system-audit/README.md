# System audit and verification boundaries — 2026-12-28

This record updates source selection and evidence navigation. The
[development plan](../../development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)
remains the sole plan. The [generated implementation inventory](../../architecture/CURRENT_IMPLEMENTATION.md)
and original execution receipts retain their respective owners. No acceptance or
production flag changes in this audit.

## Exact sources

| Surface | Observed commit | Interpretation |
| --- | --- | --- |
| Default main | `660e56ddb933c9a30740599d86ea932d07dc6f5e` | Default source; not the newest development candidate. |
| Existing integration PR #1118 | `1537e4bf38af4a87c8039b297b7e465dbbd2f37c` | Draft integration candidate, tree `d6ddc2d2d66091b281ca8d35680da3eb006af250`; mergeable but blocked when observed. |
| Paired readback PR #1119 | `7036395693dc3d8512d6fe15b41281c0254c8afe` | Follow-up source; its exact recorded dependency pair must be retained. |
| Native cluster review PR #1120 | `b5a8c4b0008c5edbda7e9388089b24716eccae2d` | Later review candidate, not an accepted combined main tree. |

The workspace inventories 26 packages and 39 procedures. All 18 M00–M17 records
still declare ordinary product integration and independent acceptance false.
These are acceptance boundaries, not evidence that no native implementation
exists and not an arithmetic product-completion percentage. In particular, a
development CLI, a reusable library, and the ordinary deployed route are three
different observations.

## Implemented components and remaining owner seams

| Area | Implemented or observed | Remaining acceptance boundary |
| --- | --- | --- |
| Chain state | Native cumulative-work fork choice, durable transition intent, recovery and explicit confirmation observations. | A confirmation returns `finalized=false` and `execution_authority=false`; it cannot directly install a model or authorize an external effect. |
| Release finality | Separate reference state machine and native read-only verifier; selected functional checks pass below. | The profile remains disabled; verifier success is not a running voting service, model-quality result, long-term custody or FinalUse. |
| Cell data | Canonical manifests, bounded CAS, complete model/environment closure, typed snapshots, TCP/BEP52, sealed handoff. | Bytes, authorship, availability, quality and local installation remain separate checks. A union of arbitrary Cells is not a compatible complete model. |
| Latest P2P candidate | #1118 includes bounded windowing, parallel peers, rarity scheduling, bounded iterative DHT and complete-release CLI. | Explicit entrypoint selection and finite budgets remain; no persisted public DHT owner, independent custodians or 72-hour WAN acceptance is established. |
| Learning | Local evaluation, selection, retention and later next-use/review components exist in their declared development profiles. | Evidence delivery, consensus inclusion, actual learning, future-task improvement and rewards cannot be substituted for each other. |
| Standard algorithm adoption | Candidate `ml-dsa=0.1.3`, explicit native/provider and TLS profiles, distinct content-commitment namespaces. | Legacy authorization consumers, actual negotiated provider/profile, key lifecycle and cross-owner migration must be qualified separately. |

The [M09 specification](../../modules/M09_DATA_AVAILABILITY_TECHNICAL_SPEC_V1.md)
already distinguishes the original BEP52 V1 256 MiB member limit, generic TCM1
64 GiB/16,384-chunk ceiling and complete-release V2 16 GiB/4,096-chunk shared
limit. These format ceilings do not reserve RAM or physical storage. The
candidate's maximum window of 64 and maximum eight parallel peers do not imply
an observed network speed or process-memory bound.

The [prior system audit](../20261227-system-integration/README.md) retains a
successful 65,762-byte, eight-chunk, four-member transfer between two private-LAN
hosts and a separate receiver readback after the source service process exited.
Its [source-bound observation](../20261227-system-integration/crosshost-source-offline-observation.json)
also retains the failed first preparation. The source host was not shut down or
disconnected; DHT was not used; model semantics and FinalUse were not executed.
This newer positive cohort must be read alongside the older failed cross-host
examples, without changing either result or inferring WAN throughput.

## Exact hosted results

The exact-main [required run 51581706042](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/51581706042)
failed. Its quality shard rejected the then-locked dependency graph, and the
cost campaign did not meet its original confirmation target. PR #1118 already
updates both lockfiles to `curve25519-dalek 5.1.0`, `serde/serde_core/serde_derive
1.0.230` and `serde_json 1.0.157`; this audit does not duplicate those changes.
An implemented dependency update is not an exact-source successful gate.

At #1118 head `1537e4bf`, the two check-run pages contain 116 observations:
85 success, 23 failure, six cancelled and two skipped. This count is a snapshot
of check records, not distinct tests or a qualification score. The
[required-baseline run 52261620872](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/52261620872)
was cancelled. A successful dynamic PR workflow does not replace it.

| Original run | Observed boundary |
| --- | --- |
| [Release finality 52261620746](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/52261620746) | All four lanes failed. The x64 head completed preceding reference controls, then `test_cell_learning_completion_join.py` refused changed original stdout before running that suite. Later native observations were consequently absent. |
| [PQ network 52261620834](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/52261620834) | The x64 head stopped at `HOLD_NO_GO: changed source: .github/workflows/chain-hepta-closure-candidate.yml`. This is an evidence/source binding failure, not a demonstrated signature-verifier failure. Independent ML-DSA C and TAP21 lanes passed their own narrower checks. |
| [Exact-source CodeQL 52261620658](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/52261620658) | Analysis and retention completed; this is distinct from the separate failing CodeQL check and is not a finding-free security claim. |
| [Four-axis controls 52261620880](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/52261620880) | Failed; contract-reader results cannot be presented as measured qualified TPS. |

Original stdout mismatch must also be interpreted with the
[public redaction record](../../security/public-evidence-redaction-20261224-r004-batch-002.json).
Its original and projected digests are different by design. Restoring sensitive
bytes to public source, or changing the old expected digest to bless a projection,
is not an integrity repair. Public structural tests and privately retained
original qualification inputs need explicit, separate ownership and receipts.

## Fresh functional reproduction

The following commands were actually executed on #1118 head `1537e4bf` in the
audit workspace. The 16 related tracked files were compared to their Git blobs
before and after the commands and were unchanged. This selected-source check
does not attest the entire approximately 4 GB tracked tree.

| Command | Result | Scope |
| --- | --- | --- |
| `bash scripts/project-preflight.sh --audit` | PASS | Repository identity and boundary only. |
| `python3 -B -m unittest discover -s formal/release-finality-v2 -p test_protocol.py -v` | 41 tests passed | Reference protocol behavior. |
| `python3 -B -m unittest discover -s formal/release-finality-v2 -p test_strict_bindings.py -v` | 14 tests passed | Exact bindings and refusal behavior. |
| `python3 -B scripts/ci/test_finality_profile.py` | PASS | Disabled-profile constraints; activation remains false. |

The [functional receipt](functional-reproduction.json) binds commands, log
digests, source files and limits. Repeating the same 55 tests on main and the
candidate does not create 110 distinct test cases. These observations do not
replace native voting, independent operators, physical power-loss tests, WAN
liveness, real model efficacy or required hosted gates.

## Engineering implications within the existing plan

Keep the existing codecs, exact artifact identities, single-owner lifecycle
journals, revocation/reorganization separation, bounded readers and failure
records. Compose chain ordering/settlement, P2P weight distribution, and Hepta
execution/evaluation through explicit contracts. Large weight bytes need not
pass through every chain validator, and ordering a receipt does not validate
the learning result described by it.

The immediate acceptance sequence is exact-source integration and required
functional evidence, ordinary owner selection/delivery/recovery, compatible
complete-version retrieval and next-use, independent model evaluation, then
independent custody/repair and full-path network measurements. Preserve the
original denominators, costs and failed attempts. A newer profile or successful
local component is not an automatic upgrade of the preceding acceptance state.

This audit publishes no protected-main merge, deployed service, consensus
activation or change to the HIA branches. Its cryptographic scope is standard
implementation inventory and functional interoperability; it contains no
cryptanalytic or work-hardness research.
