# System audit and bounded acceptance record — 2026-12-19

**Revision:** continuation after published `868e9f44e5d9894c0d670393d5a91af304cf01f6`. This revision retains the original failed observations and adds completed, source-bound diagnostic and Colab records. Its exact content identity is bound to its publication commit.

**Source baseline:** `358568c4b1c409bb6aea861235f0a465dca8cc5d` on `feature/chain-hia-native`. The repaired V6 test and diagnostic-routing changes described below were committed later in the integration lineage through `81ebfd0edda1668a5bf80860e650b15ac3c1f05f`. Their execution records retain their exact source identities; they must not be attributed retrospectively to the baseline commit.

**Authoritative development plan:** [TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md](../../../TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md). This note supplements the single plan; it does not create a second roadmap or change a production activation gate.

## 1. Claim discipline and current conclusion

The repository contains detailed protocol specifications, native implementations, defensive controls and retained execution evidence. Those categories require separate labels:

| Category | Meaning in this note |
|---|---|
| Implemented | The cited source contains the mechanism. |
| Observed | A retained command record identifies the exact source, command, environment, exit status and observations. |
| Conditional | A deduction depends on explicitly stated protocol or resource assumptions. |
| Open | A required system property or acceptance gate lacks the necessary evidence. |

The Chain remains a research and engineering basis for a decentralized intelligent network. Ordinary consumer integration and independent system acceptance remain unqualified. Historical component evidence, a successful source wrapper, or one fresh proof cannot grant whole-network execution, liveness, useful-training or production authority.

This is a public Chain-side note. It contains no private consumer source or private repository excerpts.

## 2. PoN semantics and unresolved security obligations

The current PoN ledger follows Nakamoto-style accumulated required-work selection. The native implementation computes `floor(2^256/(T+1))` with a 512-bit work representation, rejects zero targets and replaces the selected branch only when accumulated work is strictly greater. Difficulty derives from the parent's verified ancestry; MTP, future-header admission and confirmation depth/work conditions remain separate controls. Confirmation is not an external execution authorization.

The W1 profile is the exact finite-field `n=64, rank=8` relation. Complete transcript/product verification establishes that relation. It does not establish that a large-model training update occurred, that a declared FLOP cost was actually unavoidable, or that all legal reuse and preprocessing strategies have the assumed cost. Under independent uniform tickets and equal-cost attempts, `p=(T+1)/2^256` gives an expected `1/p` attempts. Those resource and distribution assumptions require qualification in the deployed system.

The current joint-source register still contains **13 open obligations and 18 unknown environment parameters**. Common prefix, chain growth, chain quality, complete delivery, honest progress, attacker resource tails, timing/target/credit composition and the native-to-model mapping must retain their open status. Conditional paid/delivered-pacer bounds are useful research results; their assumptions are not measured public-network security probabilities.

Source anchors at the baseline:

- [Native consensus](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/358568c4b1c409bb6aea861235f0a465dca8cc5d/trillionnium/crates/trnm-pon-node/src/consensus.rs)
- [W1 profile](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/358568c4b1c409bb6aea861235f0a465dca8cc5d/config/pon/work-profile-v1.json)
- [Joint obligation register](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/358568c4b1c409bb6aea861235f0a465dca8cc5d/config/pon/joint-consensus-current-source-v5.json)

## 3. V6 source aggregation: existing correction and its limits

The current V6 implementation aggregates complete increments by known source relative to the parent, evaluates the full composition and complete-source omissions, and applies source-level rounding, caps and authorized claims. Revision 18 accounts for a nonzero parent. The earlier component-level resplitting issue must not be presented as wholly uncorrected in the current implementation.

For fixed admitted source identities, parent, task, budget and caps, equal per-source sums of parent-relative increments produce equal full and source-omitted models. Deterministic evaluation then gives equal source weights and gross source entitlements. This conditional invariance does not establish admission equivalence, equal net proceeds after transaction fees, unknown common-control discovery, coalition fairness, causal credit or future-task utility.

The bounded fixture uses 25 public historical tasks. Along one monotone adoption branch with the same fixed task set, an initial score `a0` permits at most `25-a0` further strictly improving adoptions. A valid `NoUpdate` at the maximum is expected. Dynamic task-window research is a separate qualification problem.

See [the V6 owner](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/358568c4b1c409bb6aea861235f0a465dca8cc5d/trillionnium/crates/trnm-mvcc-fee/src/model_source_composition_v6.rs) and [the retained historical execution](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/358568c4b1c409bb6aea861235f0a465dca8cc5d/evidence/chain-source-composition-v6-20261112-6478/README.md). Historical execution belongs to its recorded source commit.

## 4. New two-generation acceptance test and the first real failure

The test target contains **six original tests plus one new two-generation test**, seven in total. The new case preserves the original production configuration and requires:

- 204 actual PNW1 maintenance packets through Node make/admit/activate.
- Signed submissions, commit/reveal evaluation, adoption, release and claims for two generations.
- A genuine nonzero second-generation parent derived from the first adopted artifact, with the fixed-fixture score moving from 24/25 to 25/25.
- Cold database reopening and exact active-state comparison at heights 128 and 204.
- A second budget of 100,001 units, two source entitlements of 50,000, actual claim fees and a one-unit remainder.
- The original expiry period and refund accounting, including maturing rewards. The continuation after height 204 is explicitly application-only M06 execution; it is not additional PNW1 or another cold-database experiment.

### First native attempt

The retained Desktop command executed all seven tests against the candidate source:

```text
cargo test --locked --offline --manifest-path trillionnium/Cargo.toml \
  -p trnm-pon-node --test model_source_composition_v6 -- --nocapture
```

Durable job `1a28cb83c0e-774e-76ec` returned **exit 101: six passed, the new case failed**, with a reported test duration of 127.47 seconds and total command wall time of 579.959 seconds. The 1,837-file source inventory was stable before and after the run. This failed attempt and its complete logs remain part of the evidence.

The new case completed its height-184 assertions and then indexed a temporary `contribution:` entry when checking the later persistent release. The normal mandatory transition removes a contribution when its parent no longer matches `model:current`, or when its submission round differs. After the adoption at height 184, parent-based removal occurs beginning at 185. The separate TTL branch marks eligible objects expired; it is not the cause of this missing entry.

The mistake was the added test's assumption about a temporary object's lifetime. The result does not establish a production-state bug. See [the unchanged mandatory transition](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/358568c4b1c409bb6aea861235f0a465dca8cc5d/trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs#L2790).

### Minimal test correction and repaired-candidate evidence

Only the newly added `tests/model_source_composition_v6/two_generations.rs` child was corrected after that failure:

1. Capture the actual two distinct source IDs from complete-scored contributions at height 176.
2. Recheck those IDs against the still-live contributions at 184.
3. Explicitly require the contribution entries to be absent at 185 and 204 under the unchanged cleanup rule.
4. At 204, validate the persistent composition record and source reservation entries using the previously captured identities.

The aggregate/omission artifacts and scores, payees, representatives, weights, qualification flags, reservations, claim amounts, fees, parent linkage, 204-packet path, both cold reopens and original expiry/refund assertions are preserved. No production cleanup rule, lifetime, source budget or missing-entry default was changed.

The reviewed, formatted child SHA256 is:

`4aa9136005be778a7747ad3dfd930462bd13ec78a42576881aef7edb999373c5`

**Corrected native result: all seven tests passed, exit 0.** Rerun `1a28cdd3f84-774e-77f9` completed successfully: tests 173.87 s (command 180.174 s), focused strict Clippy exit 0 (68.682 s), and package format check exit 0 (17.657 s). All 1,837 monitored source hashes stayed unchanged across every step. The completed observation includes 204 actual PNW1 blocks, cold reopens at 128/204, budget 100,001, two claims of 50,000, and a separate 1,000-transition M06 expiry continuation refunding one unit.

The complete retained record is `native-v6-attempt2/native-validation.json`, SHA256 `82c7d3dc87d7ff5c6e16c5695c153bb7a7b983d59714dec72aa10a8e170ee465`, together with original stdout/stderr and source inventories. Preserve the failed first attempt as well.

This passing record establishes lifecycle and financial conformance on the existing public fixture. Independent future-task gain, unknown common-control discovery and production activation remain outside that claim.

## 5. Historical diagnostic donors and current producer identities

Two diagnostics require genuine historical source routing because their unchanged historical checkers bind frozen source bytes.

| Diagnostic | Genuine original donor | Boundary retained |
|---|---|---|
| CHB1 held-link/receiver diagnostic | `906e6320803fc3218f0f3b87de4d1c714873b2c4` | Preserve the held-link checker and historical Rust source identity; keep current-head Rust controls separate. |
| ARM64 cache-capacity diagnostic | `6be801e92d2748f544cbf8f2ebd50fb0cd07f6c2` | Preserve the original checker, all original pins, 553 input rows and 1,106 scalar comparisons. |

The companion receipts bind current producer and historical subject separately. A donor report must retain its donor HEAD/tree. It must not be relabeled as current full-Rust qualification. Current native qualification and whole-Chain gate flags remain false unless their own independent acceptance records support them.

Observed wrapper/source controls are evidence about source routing and rejection behavior. They are not substitutes for CHB1 native/socket execution or actual hosted ARM64 program comparison. The ARM workflow's market-reputation lane continues to use the current checkout/current HEAD; it is not switched to the historical cache donor. The cache-specific ARM diagnostic and the whole-workspace selfhost compiler's ARM qualification are distinct gates.

A later genuine-donor check exposed an error in the first ARM routing wrapper: it required `hia/__init__.py`, which is absent from the donor Git tree. The donor does contain `hia/tests/__init__.py` and `hia/tests/native_support.py`; both remain bound to their actual committed bytes. The v2 companion receipt now records and checks the top-level marker's absence in both Git and the physical tree, before and after execution. It rejects an added untracked marker, a tracked marker even if physically deleted, and a broken symlink. The original diagnostic, five input pins, compiler/architecture guards, diagnostic input corpus and scalar comparisons are unchanged. Seven static methods passed after this correction; genuine-source and hosted results keep their own execution records. The first incorrect support roster and its real refusal are retained in the private audit evidence.

Subsequent hosted executions supplied bounded native observations for both historical diagnostics. The [ARM64 cache-capacity run](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/50461729190/job/155702624163) used current wrapper commit `4de183563d84fe4b47b3651031034b68d68f495c` and the `6be801e9` donor on an actual aarch64 host. Its 553 input rows and 1,106 scalar results were independently recomputed from the retained raw outputs; the retained object is an AArch64 ELF. This does not qualify the current whole-workspace selfhost compiler.

The [CHB1 receiver run](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/50463415466/job/155707944296) used current wrapper commit `8043a3285820ebcd880194b116fdf75af4f90850` and the `906e6320` donor. Its source-bound native receiver receipt records 3,575 frame bytes and four received descriptors. A separate selected current-head Rust control also passed. The artifact binds 22 current/donor source members and preserves identical tracked source before and after; executable/object identities in this artifact are runner-reported hashes, not a separate inspection of executable bytes. These are completed historical diagnostic observations; ordinary Hepta FinalUse, whole-Chain and full-current-Rust qualification remain false.

The current-head CI review also distinguished genuine expected negative controls from arbitrary failures. In budget run `50433790926`, the three historical before jobs stopped at the identical-input guard with zero native control processes and zero matched expected failures. They did not reproduce their intended native counterexamples. Source-scope admission, queued jobs and incomplete consumer groups likewise cannot be counted as complete native acceptance.

## 6. Distributed model weights: retain existing paging, state exact limits

The source already implements retained RS plan paging, complete page catalogs, bounded per-codeword restore and persistent cross-page operation budgets. Paging itself must not be listed as unimplemented.

The 16 GiB number belongs to a specific **complete paged retained union**. `MAX_CELL_PAGED_RETAINED_CHUNKS_V2=4096` in `cell/erasure/retained_plan/paged.rs`, combined with `MAX_CHUNK_BYTES=4 MiB` in `cell/manifest.rs`, limits that full union to at most 16 GiB (17,179,869,184 payload bytes). The separate `MAX_CELL_BYTES=64 GiB` bounds one Cell manifest; it does not raise the paged-union limit. The network can hold other Cells and versions outside one admitted union. Execution of a larger model through only a smaller resident window still needs an ordinary consumer/loader acceptance record.

See the baseline [paged plan](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/358568c4b1c409bb6aea861235f0a465dca8cc5d/trillionnium/crates/trnm-data-availability/src/cell/erasure/retained_plan/paged.rs), [manifest limits](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/358568c4b1c409bb6aea861235f0a465dca8cc5d/trillionnium/crates/trnm-data-availability/src/cell/manifest.rs) and [paged restore](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/358568c4b1c409bb6aea861235f0a465dca8cc5d/trillionnium/crates/trnm-data-availability/src/cell/erasure/retained_plan/paged/restore.rs).

The remaining storage goal is ordinary consumption of the exact version closure, retention over promised lifetimes, repair in independent failure domains, and a bounded live set with prefetch, cancellation and real device loading. Content identity, model quality and continued availability are distinct claims.

## 7. Post-quantum evidence and migration

Real post-quantum signatures and hybrid transport components are implemented. The repository also retains a fresh RISC Zero 3.2.0 proof and independent verification. This progress must be acknowledged; it does not automatically qualify every legacy host, verifier profile, receipt/image namespace or deployment path.

Keep remaining migration scopes, key custody, hash/work assumptions and ordinary consumer acceptance explicit. The whole end-to-end quantum-security and production-activation claims remain unqualified.

- [Current migration note](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/358568c4b1c409bb6aea861235f0a465dca8cc5d/docs/security/RISC0_MIGRATION_CURRENT_V3_20261218.md)
- [Fresh proof C1](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/358568c4b1c409bb6aea861235f0a465dca8cc5d/evidence/pon-w1-risc0-current-v3-20261218/fresh-proof-c1/proof-c1/result.json)
- [Independent verification C2](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/358568c4b1c409bb6aea861235f0a465dca8cc5d/evidence/pon-w1-risc0-current-v3-20261218/fresh-proof-c1/independent-verify-c2/result.json)

## 8. Remaining acceptance work

Preserve deterministic application, source-level reward and content-closure semantics while closing normal consumer paths. Measure qualified ledger goodput, useful computation, useful model improvement and model-weight access separately. Component microbenchmarks and short cold bursts do not establish sustained public-network throughput.

Priority records now include full current consumer/profile completion, ordinary consumer integration, long-lived independent availability and real resource calibration for the 13 open consensus obligations. The completed historical donor diagnostics above retain their own narrower scope. Each record must identify its source, exact command, assumptions, complete observations and before/after source inventories; retain failures alongside successes.

Bitcoin-NG, Prism, GHOSTDAG and parallel-chain fast difficulty adjustment are research comparison arms. BFT dissemination/order separation can inform scheduling, while importing committee assumptions changes the permissionless trust model. Compare complete backends under equal work, data, resources, sustained demand and confirmation-risk targets.

Closure remains per property and per retained, source-bound execution record. Whole-system closure and production activation remain unqualified.


## 9. Published evidence package

The [native evidence index](../../../../../evidence/system-audit-20261219-8d0f/README.md)
links the exact completed validation record and compressed complete evidence.
The archive retains both attempts and all recorded source inventories without
turning the failed first attempt into a successful observation. These files
supplement the execution claim above; they do not alter any qualification flag.
The [fresh restored-source receipt](../../../../../evidence/system-audit-20261219-8d0f/source-corpus-8043a32-restored.json)
records the original checker actually passing on published `8043a3285820ebcd880194b116fdf75af4f90850`: 3,622 exact blobs, 3,526 required paths, exit 0, with HOLD/NO-GO and all qualification boundaries retained. The earlier interrupted cloud invocation remains unknown and was not reused as this result.
The [W1 primitive build provenance](../../../../../evidence/w1-primitive-colab-20261219-8d0f/README.md) retains the complete
52-member Desktop build packet, original observer, builder, source snapshots,
resolved graph, and lockfile. The separate [completed Colab CPU observation](../../../../../evidence/w1-primitive-colab-20261219-8d0f/COLAB_RESULT.md)
retains all 32 measured samples and 2 warmups in the complete original 13-member
output packet. It measures the generic primitive API on one allocation;
network TPS, fastest-prover cost, work hardness and production qualification
remain unclaimed. The [prepared-path build input](../../../../../evidence/w1-prepared-colab-20261219-8d0f/README.md)
retains a separate 40-member packet for a within-run comparison of three existing
legal APIs with explicit setup and teardown. It is compiled input with no native
measurement in that build record. Its separate [completed prepared-path observation](../../../../../evidence/w1-prepared-colab-20261219-8d0f/COLAB_RESULT.md)
retains four measured material cohorts with eight challenges each and one warmup
cohort. Setup, eight proof generations/drops and teardown are paid per cohort;
the observed producer-lifecycle wall medians are 3.67019025 ms/proof for generic,
1.5505429375 for PreparedTask and 1.4682853125 for legal FullLimb. Shared material,
Header work and full verification are separate costs. These within-run data
show that the generic path is not the only legal cost profile; they do not
establish a fastest algorithm, nonce-search cost, network TPS or quantum hardness.

The [conditional research materials](research/README.md) preserve the target-credit,
RS failure-domain and prequential-adoption derivations, arithmetic and their
explicit assumptions. The 13 open joint obligations and 18 unknown parameters
remain open. Historical review hashes retain their original scope.
The [resource-to-delivery interface](resource-delivery/README.md) adds the conditional
common-responsibility service-curve derivation, its exact synthetic arithmetic
and independent review. Zero initial backlog, ordering, complete dependencies,
finite-window completion coverage and lifetime risk accounting are explicit
assumptions. No actual minimum service constants or joint consensus parameters
are established by that derivation.

The [partial-release build provenance](../../../../../evidence/partial-release-colab-20261219-8d0f/README.md)
provides the complete 49-member original Desktop build packet in one XZ
representation. Its original tar bytes, source, raw logs, Cargo graph, lockfile
and ELF are retained. The separate [completed partial-release CPU observation](../../../../../evidence/partial-release-colab-20261219-8d0f/COLAB_RESULT.md)
retains all six cases and twelve phases in the original 15-member output packet.
It measures same-process loopback suppliers, empty/warm consumer CAS and fresh
admission on the public tensor fixture. Whole-process CPU/RSS are not assigned
to phases, and frame-budget reservations are not completed-message counts.
Ordinary-model, independent-network and production qualification remain unclaimed.

The [resident-hot build input](../../../../../evidence/resident-hot-colab-20261219-8d0f/README.md)
retains the complete 56-member v2 Desktop build packet and the complete original
40-member v1 failed build. The new observer uses the existing same-task checked
local accessor on one admitted snapshot, with a first call and four later calls
per case. Only compilation and source/provenance checks have completed in these
build records; no resident-hot execution, performance improvement, ordinary
consumer integration or production qualification is claimed by this input.

The separate [completed same-task resident observation](../../../../../evidence/resident-hot-colab-20261219-8d0f/COLAB_RESULT.md)
retains all 50 original records from six cases and thirty checked computations,
including twenty-four later uses of the same admitted handle. Original case-wall
time divided by five calls has medians 0.283356839 s and 0.5603662178 s for the
two fixed tensor sizes. Admission, guarded computation, bookkeeping and actual
cleanup keep their separate boundaries; whole-process CPU/RSS are not phase
measurements. This prefilled local-CAS experiment is not network/model quality
or ordinary Hepta FinalUse qualification. The first failed build and historical
build-only records remain intact.

The [conditional retention and repair interface](cell-retention/README.md)
connects distinct-index failures, finite-prefix completed repair service and
closed-window recoverability. It retains FIFO/bounded reordering, packetization,
shared resource allocation, zero initial debt and finite-horizon assumptions.
No actual worst-case repair constants or new repair protocol are established;
long-term availability and the 13 obligations / 18 unknown parameters remain open.

The [isolated Transformers 5 / Torch CPU successor record](transformers5-successor-r1/README.md)
retains both original 42-control outcomes: 35 pass with seven setup errors, then
41 pass with one tokenizer-state failure after one explicit default-RoPE
normalization candidate. Eighty-two finite RoPE controls and two fixed complete
SmolLM component observations passed within their own scope. The full pilot and
production migration remain unqualified. Original and directory-normalized
public hashes are separately recorded; the presented lock and harnesses were
not executed, and no default profile or production loader is changed. Later
pilot attempts must add their own exact sources and outcomes without rewriting
these earlier failures.

The separate [isolated full-pilot record](transformers5-full-pilot-r1/README.md)
retains a later run in which all twelve original CLI phases completed, exit 0,
under their unchanged per-phase limits. Its 505.275261077-second wall time
belongs to that complete isolated trial. All three trained roles emitted the
same `yes` response on all eight calibration/evaluation requests; gain against
the strongest comparator was zero. Completion is therefore an execution
observation, with no independent quality, useful-improvement, ordinary-consumer
or production qualification. The earlier 41/42 tokenizer-state failure remains
in the prior record. The public representation maps all 101 retained original
members: 85 byte-identical, 15 with declared directory-prefix substitutions,
and one complete logical ledger representation with one host value replaced.
It preserves all 27 event rows, the policy row and the original event
root/previous fields; it does not claim the presented ledger can be replayed
or that its changed payload passes the original hash-chain check. The
[separate presentation review](transformers5-full-pilot-r1-independent-review.json)
records those byte and row comparisons without rerunning the model.

The [optimal-access array-code reference](../../../../../evidence/cell-msr32-optimal-access-20261219-8d0f/README.md)
adds a separately named research profile for the published Ye–Barg
Construction 4, specialized to `n=6, k=4, ell=32` over GF(256). The first
bounded correctness run passed 144 fixed inputs, 864 single-column repairs and
2,160 double-erasure recoveries, plus 144 independent encoding comparisons.
Two explicit pairs of independent stripes supplied twelve normalized 64-byte
single-column repair records and thirty double-erasure records. All five
helpers supply sixteen original symbols per 32-byte stripe; the two-stripe
64-byte target uses 160 payload bytes and 160 selected-symbol reads, compared
with 256 bytes from four complete columns. This is a semantic symbol-access
count, not measured disk/page I/O or authenticated network goodput. Five
correct helpers, new codec/layout identities, authenticated range retrieval,
bounded repair service and ordinary Cell integration remain explicit
conditions. No production RS implementation, codec namespace, deadline,
qualification flag or existing original experiment was changed.

The [coordinate-authentication reference](../../../../../evidence/cell-coordinate-authentication-20261219-8d0f/README.md)
adds one separate bounded run over arbitrary coordinate vectors. Its original
ninety valid multiproofs and ninety fixed controls in each of two changed-input
groups completed under the original limits, with the exact source, full result,
stdout/stderr and terminal retained. It did not execute the C4 codec or establish
that the six fixture columns are one legal codeword. The public packet maps all
fifteen original members, twelve exact and three with declared peripheral
literal substitutions, and adds the representation manifest as member sixteen.
Two separate readback reviews normalize only an internal execution label, with
both identities retained. The
[independent presentation review](../../../../../evidence/cell-coordinate-authentication-20261219-8d0f-independent-review.json)
checks those byte and field boundaries without rerunning the reference.

For the stated coordinate tree, five-helper proof bytes are 2560, 1280, 640,
320, 160 or 2560 depending on the selector; complete six-tree digest caching
uses 12096 bytes before container and manifest overhead. At `g=4096`, data
plus this layer's worst-selector proof is 37.01171875% below the 524288-byte
data-only baseline before the additional manifest, authorization, framing and
recovery bytes `E`. A positive byte advantage requires `E < 194048`; its actual
fraction is `(194048-E)/524288`. This is conditional byte arithmetic, not
measured network throughput. The final layout also shows that the
stated aligned mapping to existing 16 KiB BEP52 leaves requires `160g`
complete-leaf payload for bit0, bit1 and parity selectors, so the coordinate
tree's `80g` figure cannot be transferred to that mapping. Legal-codeword
admission, authorized roots, timely independent helpers, complete Cell/CAS
repair, physical I/O, WAN, long-term availability and ordinary FinalUse remain
separate obligations. No production protocol or qualification flag changes;
the thirteen open obligations and eighteen unknown parameters remain open.

## 10. Explicit tokenizer semantics continuation

The [captured-backend tokenizer v2 contract](../LLM_TOKENIZER_CAPTURED_BACKEND_V2.md)
adds two real opt-in factories for a complete pinned directory or immutable
material capture. Both preserve the captured backend and apply the explicitly
admitted wrapper policy. The first bounded run passed fourteen new functional
methods with no skips, errors or failures, including an independent backend
reference and nontrivial authored BPE processing. The old 41/42 tokenizer-state
failure and original test bytes remain unchanged; this does not rewrite that
result or replace the default runtime.

The source-bound [validation record](../../../../../evidence/tokenizer-captured-backend-v2-20261219-8d0f/validation.json)
distinguishes its derived public summary from the retained private original
result. Its unittest log and observations are original public bytes. The tiny
fixture constructs weights but does not run a model forward pass or training.
Complete fixed-model loading and a constrained decode through an explicitly
bound v2 consumer remain the next separate research gate. No issuer, FinalUse,
ordinary Hepta completion, quality improvement or production qualification is
created by these fourteen controls.


## 11. Explicit tokenizer v3 and a complete loaded-model consumer

The v2 fourteen-test event above remains unchanged. A later inspection of the fixed complete SmolLM materials found partially specified AddedToken dictionaries in `special_tokens_map.json`; v2's full-attribute-only profile did not qualify that material. A separate v3 profile now treats each supplied field as an assertion against the complete captured backend and complete declared token metadata. Missing attributes are taken only from those matching captured representations. Unknown, conflicting, incomplete or incorrectly typed metadata is rejected. The old Transformers 5.17 result of 41 passing tests and one tokenizer-state failure remains historical; no old expected value or dependency default was changed.

Eight new controls actually ran with zero failures, errors or skips. A separate source-bound consumer then used the same complete captured bytes to load all 272 source tensors and the v3 tokenizer, verify actual loaded parameter bytes, tied object/storage aliases, configuration, both RoPE buffers and the declared runtime closure, and execute two fixed prompts. It produced exactly 16 forward calls and 16 generated tokens under the explicit eight-step/no-EOS-stop research policy. The first and final loaded-state root were equal. The parameter root alone does not represent the full execution state. Source/environment/material and Git state remained identical across each event.

The full runner process, including final collection and process exit, took 78.146852816 s inside the original registered 180 s wall limit. The two audited requests took 39.568512871 s; their 16 forward API intervals summed to 2.739642994 s and their 32 light checks to 20.182474987 s. These are nested scopes, not summable table alternatives or TPS. Light checks include tokenizer serialization and other module/config/alias/runtime checks, so their total cannot be attributed to tokenization alone. Whole-process CPU was 74.837260 s and peak RSS was 1,678,921,728 B; neither is allocated to individual phases.

The [v3 implementation and result contract](../LLM_CAPTURED_BACKEND_LOADED_CONSUMER_V3.md) and [public evidence](../../../../../evidence/tokenizer-loaded-consumer-v3-20261219-8d0f/README.md) distinguish the exact frozen sources, original runtime evidence and presentation-only path changes. The new callable research consumer is not installed on the ordinary Hepta app-server path and does not create selection/CURRENT/owner configuration, an issuer or FinalUse. Quality improvement, ordinary Hepta, Cell admission and production qualifications remain false. A future checked-snapshot optimization must be separately reviewed and measured; none is counted as executed here.

## 12. C4 and coordinate authentication: complete finite A reference

The [A reference record](../../../../../evidence/cell-c4-joint-reference-20261219-8d0f/README.md) publishes the unchanged 622-member original tar stream in one losslessly recompressed XZ. One ordinary Colab CPU event completed 24 single-column repairs, 34 complete-source recoveries, 256 retained normal wire records and 31 registered rejection controls. The complete-source path additionally re-encodes all six column roots. Independent record checking reconstructed the four sources and compared all retained normal outputs and wires; it did not repeat the codec experiment.

The measured process used 44.891215 CPU seconds and 47.603876656 seconds from process launch to completion, with peak RSS 57,593,856 bytes. These whole-process observations are not per-phase costs, WAN goodput, proof of physical disk access savings, or a production codec qualification. A1 column reconstruction, A2 source reconstruction and the existing native complete Cell-chunk/CAS success condition remain separate. The B bridge has its own source, build and execution contract; this A publication supplies no B native outcome or owner/FinalUse authority. All existing qualification boundaries stay false.

## 13. One checked tokenizer snapshot per retained guard: V4 finite consumer

The V3 section above records its historical execution boundary. A separate [V4 implementation and completed-event contract](../LLM_CHECKED_SNAPSHOT_LOADED_CONSUMER_V4.md) now records the subsequent reviewed optimization and [complete public evidence](../../../../../evidence/tokenizer-checked-snapshot-v4-20261219-8d0f/README.md). The new API performs one actual tokenizer check inside each existing guard and returns immutable checked bytes with a fresh decoded contract copy. It does not cache authorization across guards. All original source/tensor/config/RoPE/alias/runtime checks, 32 per-forward guards, four request boundaries and the initial/final full states remain. Its trust scope is still a single trusted owner with no concurrent writer.

Six new controls passed without failures, errors or skips. One new full event executed the same two prompts and exactly 16 forward calls/16 generated IDs under the fixed eight-step/no-EOS-stop rule. Each version's roots were recomputed independently, retaining V4's new domain and two explicit identity fields; all remaining loaded-state semantics and all 16 original logit hashes/IDs matched the read-only V3 reference. The old model and 14/8/42/82/pilot events were not rerun or reclassified.

The six-control and full workers completed in 114.476604067/70.641816977 seconds within independently enforced 120/180-second wall budgets, including finally, receipt and process exit. In the separate single V3/V4 events, 32 light-guard intervals totalled 20.182474987/8.582972731 seconds; complete-request intervals were 39.568512871/26.703959358 seconds, while forward API intervals were 2.739642994/2.824072671 seconds. These nested boundaries do not constitute a randomized or repeated performance study, statistical speedup guarantee, pure-kernel throughput or network TPS. The source-derived duplicate-call reduction is distinct from attributing every measured time difference to that change.

The public representation contains 87 members: 77 exact original mapped members, nine members with only declared presentation substitutions, and one public manifest. All four new research Python files retain their actual frozen bytes. Ordinary Hepta app-server integration, Cell admission, FinalUse, quality improvement and production qualification remain false.
