# System integration source audit — 2026-12-31

This dated review records source and retained evidence. It follows the [sole development plan](../development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md); it is not another plan, a fresh execution receipt or an acceptance grant. No native benchmark, hosted campaign or model-training experiment was rerun for this document. No configuration or acceptance flag is changed.

## Exact source selection

| Surface | Reviewed commit | Interpretation |
| --- | --- | --- |
| Default `main` | [`660e56ddb933c9a30740599d86ea932d07dc6f5e`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e) | Published default source at review. |
| Ordinary Rust candidate, PR #1118 | [`1537e4bf38af4a87c8039b297b7e465dbbd2f37c`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/1537e4bf38af4a87c8039b297b7e465dbbd2f37c) | Separate integration candidate; its additions and receipts are not automatically on main or HIA. |
| HIA candidate, PR #949, initial review | [`9d2d48489b19cb81eade8cedb33831691bf895b9`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/9d2d48489b19cb81eade8cedb33831691bf895b9) | Initial semantic review; component migration and ordinary product acceptance remain separate. |
| HIA candidate, concurrent maintenance integrated | [`010f1261d7afa6de31965a71b9ad878f9a0c4060`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/010f1261d7afa6de31965a71b9ad878f9a0c4060) | Direct successor preserving the formatting stderr bytes under the correct raw extension; integrated before the initial maintenance patch. |

The candidate advanced again during publication. The maintenance changes were rebased normally onto [`8d6ca3594c70e68f0a577bfa0e516b121cd1c183`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/8d6ca3594c70e68f0a577bfa0e516b121cd1c183), preserving its two concurrent commits and their 23 changed paths, including source corpus transitions v33/v34. None overlapped the four maintenance files.

Repository update time, the top of a long PR description and an old test inventory are not substitutes for a commit and its exact receipts. Future edits to this document must preserve the identities of historical observations.

## Present completion boundary

Detailed technical documentation exists: the sole plan, module ownership, versioned protocol and resource contracts, HIA owner qualifications and retained experiment reports. The empty root README at the reviewed HIA source concealed those entrypoints; it did not mean that the project lacked technical specifications.

The [pinned HIA configuration](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9d2d48489b19cb81eade8cedb33831691bf895b9/config/consensus-mainline.json) registers `invariant-driven-native-application-candidate`, with `active_consensus_implementation: null` and the runtime, work-profile, production, public-testnet and release acceptance fields false. The [generated view](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9d2d48489b19cb81eade8cedb33831691bf895b9/docs/architecture/CURRENT_IMPLEMENTATION.md) retains unaccepted ordinary-product and independent-operation rows. These fields describe acceptance scope; native development CLIs and reusable implementations do exist. They do not support a meaningful single completion percentage.

The [HIA whole-project audit](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9d2d48489b19cb81eade8cedb33831691bf895b9/hia/AUDIT.md#L1665-L1693) retains open system I/O, durable Node integration, service-budget, cross-target, model-loop and retirement obligations. Isolated native handoffs cannot close the complete replacement boundary.

## Evidence domains

Each row below is a retained observation at its original source, not an execution on the HIA head reviewed here.

| Evidence | What it establishes | What remains outside its scope |
| --- | --- | --- |
| [BEP52 interop, PR #1082](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1082), original source `a1ec973d8be0927f2ad3ee877074f67cc8e27770` | Bidirectional native/libtorrent 2.0.13 transfer of an 8,388,860-byte synthetic tensor member. The earlier 2.0.12 short-tail failure is retained. | Public swarm operation, independent custody, full model execution and WAN qualification. |
| [Two-host observation](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1537e4bf38af4a87c8039b297b7e465dbbd2f37c/docs/audit/20261227-system-integration/crosshost-source-offline-observation.json), original source `66585be5b018df47fcc005ea9cb9ef544dd3e88d` | 65,762 bytes, eight chunks and four members transferred to an empty receiver cache; local typed readback succeeded after the source service exited. | Same-administrator LAN; source host was not shut down. No DHT use, model semantics, FinalUse or performance qualification. |
| [BT owner convergence](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1537e4bf38af4a87c8039b297b7e465dbbd2f37c/docs/development/specs/pon/CELL_BT_OWNER_CONVERGENCE_V1.md), original source `031d442dd0acb693afcfaf42f9cc4db446ba52cb` | A retained 279,627,268-byte complete-version research path with repair, typed readback and two forwards. | Ordinary Hepta CURRENT/FinalUse, real funding, independent operators and model efficacy. |
| [Member scheduling](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1537e4bf38af4a87c8039b297b7e465dbbd2f37c/docs/development/specs/pon/CELL_BEP52_MEMBER_SCHEDULE_V1.md), original source `8c5dd3949d89f84cdeeefcb26028b2bfd366c6dd` | Six paired AB/BA comparisons for one synthetic workload; cold paired median ratio 0.7994847602, warm ratio 1.0081121395. | A general speedup, controlled WAN result, real-model benefit or fresh HIA execution. |
| [Native confirmation campaign](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/evidence/pon-throughput-confirmation-20261112-b192/HISTORY_1800S_NATIVE_X64_ARM_INDEPENDENT_READBACK.md) | Retained failure: zero of three accepted campaigns, zero of nine qualifying phases, three of 27 scheduled in-window confirmations. | Qualified business TPS. These historical results are not a new failure measurement of the current candidates. |

The [four-domain contract](../../formal/throughput-v1/README.md) keeps confirmed unique transactions, independently useful tasks, complete verified weight acquisition and actual model execution separate. Submit ACKs, repeated fixtures, blocks, byte checks and forward counts cannot be pooled into one TPS. Current qualified product throughput is unestablished; assigning either a promotional TPS or an invented zero is unsupported.

## Branch and storage integration findings

The Rust candidate includes explicit request windows, parallel peers, partial sources, bounded discovery, complete-release acquisition and additional opt-in scheduling/readback profiles. Its [current profile table](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1537e4bf38af4a87c8039b297b7e465dbbd2f37c/docs/development/specs/pon/CELL_BEP52_PEER_V1.md#L226-L295) distinguishes these entrypoints. The [Rust parallel engine](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1537e4bf38af4a87c8039b297b7e465dbbd2f37c/trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/parallel.rs) and [HIA parallel engine](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9d2d48489b19cb81eade8cedb33831691bf895b9/trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/parallel.rs) differ. Preserve an explicit source/interface comparison when integrating them; neither branch inherits the other's functionality or tests by name.

The [Rust complete-release CLI contract](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1537e4bf38af4a87c8039b297b7e465dbbd2f37c/docs/development/specs/pon/CELL_BEP52_PEER_V1.md#L438-L557) remains single-invocation: restarting a process creates another reservation, and stdout is not a durable operation journal. A marker can have been linked before a later failure. The existing Hepta owner must reconcile that state and retain remaining resource obligations across restart. A successful byte-plane fetch does not move CURRENT or grant FinalUse. The separate strong-content release path is not automatically selected by the ordinary TCV1 CLI.

Distributed Cell storage is a viable composition of these components when the union covers one exact complete version. The [complete-version contract](../development/specs/pon/CELL_COMPLETE_VERSION_V1.md) binds model and environment closure; arbitrary cells from different tokenizer, router, tensor, quantization or runtime versions do not become a compatible model merely by having valid individual hashes. The [storage acceptance contract](../development/specs/pon/CELL_STORAGE_NETWORK_ACCEPTANCE_V1.md) additionally requires retained availability, placement, renewal, repair and retirement. Peer discovery alone provides none of those obligations.

## Existing integration gates that still require evidence

The following readback criteria restate existing contracts; they do not create a second roadmap.

| Boundary | Required closure evidence |
| --- | --- |
| Exact integrated source | One pinned Chain/Hepta/toolchain pair, preserved source inventories and original test selection, required checks on the actual head and prospective merge. Component receipts keep their original identities. |
| Ordinary Hepta entry | A real authorized task through the installed caller, its selected context and Decision, existing provider/resource/artifact owners, and actual independent outcome. The [recorded source audit](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1537e4bf38af4a87c8039b297b7e465dbbd2f37c/docs/audit/20261227-system-integration/README.md) distinguishes the compiled HTTP path from historical PoN adapters. |
| Durable operation and adoption | Complete bytes and actual loader identities, one existing operation journal, persistent budget and revocation frontiers, generation/drain fences, and reconciliation after lost ACK, cancellation, partial download, disk-full or process cuts. No duplicate effect or second CURRENT owner. |
| Mechanical learning loop | The [existing handoff criterion](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1537e4bf38af4a87c8039b297b7e465dbbd2f37c/docs/protocol/pon-nakamoto-v1/details/HEPTA_HANDOFF.md#L446-L471): three real consecutive cycles from the actually installed predecessor, independent evaluation, valid Adopt/NoUpdate, an ordinary newly authorized next task and cold recovery. Future-task improvement needs its own prospective equal-budget evidence. |
| Independent storage | The original complete retained set, independently administered failure domains, actual renewal/repair and the specified fault/WAN campaign. Multiple endpoints or local storage slots do not establish independent operators. |
| Resource and performance | Measure the four original throughput domains with full failures, deadlines, recovery, CPU, memory, disk and wire costs. Keep ordinary service and research envelopes separate; preserve durability and verification semantics. |
| HIA completion | Complete caller and durable-owner integration, supported-target/service-budget qualification, and actual replacement evidence before retirement. Kernel or source counts cannot discharge these obligations. |

The present architecture should retain the [model-commons responsibility split](../protocol/pon-nakamoto-v1/MODEL_COMMONS.md): Chain records shared versions, task decisions and settlement; Hepta owns training, evaluation, artifact selection and effects; the Cell plane supplies verified, retained bytes. Chain confirmation cannot establish a model's usefulness or replace local execution authority.

The [recorded performance audit](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1537e4bf38af4a87c8039b297b7e465dbbd2f37c/docs/audit/20261227-system-integration/README.md) identifies full State/history reads in confirmation and repeated State reads during reorganization. The storage scheduler also retains synchronous verification/cache/readback work. Profile these original paths before promoting batching or concurrency changes; call-count reduction is not measured throughput. Existing component progress supports continued integration, but the reviewed evidence does not yet establish a complete decentralized Hepta evolution service.

## Audit-time maintenance and verification scope

The initial review reproduced a real format error: `hia/qualification/current-initialization-20261222-913b/history-worker-format-original-stderr.json` was 1,296 bytes of failed `cargo fmt` stderr, not JSON. Its first character produced the same JSON decoding message as the retained [V64 physical run](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/52914399649). The original command's failure remains evidence. A bounded scan of 711 named or small JSON paths, representing 462 unique blobs, found this one format mismatch; that scan is not the entire JSON corpus.

The concurrent `010f1261` commit corrected the name to `history-worker-format-original-stderr.raw`, updated the current publication manifest and its README identity, and preserved the raw Git blob `f28c9f5c5f309563323573557bf97722a9e47c60`. The original capture, command receipt and failure report retained their blob identities. This maintenance patch was fast-forwarded onto that existing work; it does not duplicate or claim authorship of the raw rename. No JSON directory exclusion was introduced.

The additional checker change attaches the actual source path to existing JSON syntax, duplicate-key, nonfinite-number, float-range and Unicode refusals. Symlink refusal still precedes decoding; file-system errors retain their existing behavior. Eight targeted diagnostic tests and five retained parser/path tests passed on Linux Python 3.12 and macOS Python 3.14.3. These are the same 13 methods on two environments, not 26 independent coverage conditions. The first macOS run retained a failure in an existing fixture's `/var` versus `/private/var` comparison; canonicalizing only the temporary fixture root resolved it while the actual symlink refusal checks remained enabled.

Project preflight, the unchanged 30-package workspace declarations and 192-package lockfile, and the new Markdown targets were checked against the selected Git tree. This is not a fresh Cargo metadata, strict Clippy, complete source-integrity or native qualification receipt. Complete materialization of the large partial clone failed its network transfer deadline and was retained as an infrastructure limitation. Full required checks and ordinary-product acceptance remain separate gates; this patch changes no production, runtime, work-profile, model-efficacy or retirement flag.

## Concurrent component progress retained

The [current persistent WAL comparison](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8d6ca3594c70e68f0a577bfa0e516b121cd1c183/hia/qualification/current-persistent-wal-20261231-5708/README.md) records 16 source/routing controls and 11 current-lock comparison tests, including eight histories per backend, cold reopening and actual linked writer/reader calls. This is newly published component evidence reviewed during the audit, not a rerun by this maintenance change; whole-Node ownership and retirement remain separate.

The [typed M05 metadata comparison](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8d6ca3594c70e68f0a577bfa0e516b121cd1c183/hia/qualification/mempool-typed-metadata-20261231-5708/README.md) records four tests and 1,320 actual calls per Direct/Selfhost backend. It preserves original adapters and queue ownership. Ordinary Cargo selection, mutable-callback integration and the complete profile combinations remain unaccepted. Neither concurrent commit closes the nine global HIA gates.

## Exact publication parent

The maintenance commit preserves the concurrent source at [357ab8ad36cc02eefd38143b27a4af49d367ce35](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/357ab8ad36cc02eefd38143b27a4af49d367ce35). Earlier component observations above retain their pinned source and execution scope. This final parent was integrated through an ordinary rebase after checking that the four maintenance paths, project publication boundary, hooks and workflow definitions did not overlap. HIA component qualification routes remain owned by the preserved concurrent commits.
