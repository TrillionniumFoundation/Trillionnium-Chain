# Adversarial system review: PoN, Hepta, Cell availability and PQ

This review is subordinate to the [sole development plan](../../TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md).
It records a bounded engineering/audit increment, not a new activation plan.

## Source identity and maturity

The first native experiments use Chain
`e343c402d7a6af5db47e149692526aa3e253ddcd`. The audit then retrieved development
head `61e9e73113653c23fc53e6dba5e8bd68a1a08577` and reviewed all 42 changed paths.
The initial 32 audit-modified paths did not overlap those paths. A subsequent
six-path upstream increment, `6cdea8ee23610baa3d9466771ffb578d9f46554a`, adds the
bounded storage source owner. The final candidate preserves both increments,
including the complete 1,751,705-byte upstream development-plan prefix. The 41
nonconflicting audit files were byte-identical at reconciliation; the two exports
in `cell.rs` and the current corpus were merged from their actual sources.
Cargo, lock, node, crypto and HIA bytes did not change in this second increment.
Earlier native observations retain their original base; DA and dependent Clippy
receive separate validation on the final combined source.

The old `main` at `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` is not the latest
development implementation. Preserve the existing integration candidate into main.
The reviewed Hepta main is `215ae819345d0211b512edcbfbe59a03176ee4b8` and the
Runtime source is `f9dfe4f4b7ddebe0f715c051b0a1dac31316fbf9`.

There are 29 actual Rust workspace packages. The current truth remains
`invariant-driven-native-application-candidate`; the work profile, complete runtime,
public testnet, release and production activation remain unqualified. Existing
native components and tests are substantive implementations. Their success cannot
be added up to a meaningful whole-system completion percentage.

## Concrete corrections in this increment

### V2 storage and complete-release DHT

The original DHT query/lookup public interfaces accepted only the V1 16 KiB binding.
The V2 larger-storage-chunk binding and the complete release's private reservation
could not use them. An external API compile probe failed on e343 and succeeded with
the patch. This is an integration/accounting gap, not a demonstrated authentication
bypass.

The new V2 wrappers reuse a private binding abstraction and the original engine.
`query_member_dht` and `lookup_member_dht` validate the current plan, loader and
member before sending UDP, and retain the same release session, absolute deadline,
cost counters, cancellation latch and query transaction-ID reuse checks. No fresh
budget, automatic TCP connection, provider authority or activation is created.

The DHT routing key remains the standard 20-byte truncation. The caller's full
32-byte infohash survives locally, and later TCP metadata checks still validate the
full hash and exact mapping before accepting chunk and payload bytes. Contact hints
are not content authentication or a retention commitment.

Ten new ordinary tests exercise UDP/TCP and refusal/accounting paths. On the first
exact component candidate, all 997 DA library tests passed, with zero ignored, and
locked/offline strict Clippy passed. The later candidate validation is recorded in
the evidence summary with its own source identity; no baseline result is silently
relabelled.

The subsequent upstream source owner pins one roster of at most eight members and
retains one ordinary peer reservation plus one source-work budget across calls.
Four added real TCP/CAS tests cover cross-member exhaustion, missing CAS/malformed
handshake charges, cancellation after an external flag clear, and invalid roster
or expected-manifest refusal. On the final 6cdea combination, all 1,001 DA tests
passed (zero failed, ignored or filtered; 85.34 seconds), and both strict Clippy
invocations passed. DA has no additional public features; the second invocation
reuses the same target and is not independent expanded-feature qualification.

Complete source preparation precedes the handshake, so a cheap disconnect can
consume the admitted read/hash budget. Cooperative Linux thread-CPU accounting is
not a hard process CPU/RSS bound or guaranteed useful service. This source owner
retains charges only within that owner: constructing another owner creates another
reservation. The caller's global owner admission and capacity remain separate.
The source owner
does not grant DHT announce, version selection, installation or FinalUse authority,
and it does not borrow the complete release's separate connection allowance. See
[`native-da-validation-6cdea.json`](../../../../evidence/adversarial-system-audit-20261217/native-da-validation-6cdea.json)
for the exact source interval, commands and retained scope.

### Current source maps and feature/build inputs

The e343 current PQ correspondence and hash-use maps had stale `cell.rs` bytes;
the curated authority-effect map had stale `ingress.rs` bytes; the root-dependency
map had stale workspace/lock/node Cargo bytes. Historical files were obtained and
reviewed before updating current maps. Reexports and explicit default-off HIA
routes do not change the retained hash-use semantics. No third-party version or
checksum changed in the workspace Cargo differences reviewed for that initial
repair. The separate zkVM host-lock review below includes third-party upgrades.

V37 adds one more explicit default-off node feature. The root map now binds that
actual manifest. Negative controls reconstruct and reject both the earlier
`493fce2a...` and the e343 `876d050d...` snapshots. Root inspection covers the same
46 declared paths and still returns HOLD, null lifetime risk and false qualification.
The curated source map is not complete transitive dependency or call-graph coverage.

Two retained workflow feature lists and their exact assertion omitted active optional
features. The current explicit roster is seven, with equality and rejection controls
preserved. The throughput workflow's all-feature Clippy also needs the explicitly
selected HIA compiler. Its preparation now reuses the original fixed-point recovery,
checks actual 673,903-byte E3 content against the independent digest, and exports only
the reviewed selfhost environment after all checks pass. All inputs/outputs are under
RUNNER_TEMP outside the Chain source. It does not create a fallback or full-cold
qualification. Default-feature libtests remain separately named.

The same explicit preparation is now present in both original all-workspace
workflows; their gates, feature sets and ARM matrix remain. The V37 x86_64
node/mvcc all-targets/all-features strict Clippy, formatting and both Cargo graphs
passed with the actual fixed compiler and V37/V33 native archives. ARM native HIA
is still open: the retained compiler and generation boundary qualify only the
x86_64 target. Default node/mvcc runtime tests were not executed in this lane.

The final 6cdea combination repeats the original strict all-targets/all-features
node/mvcc Clippy (exit 0; 41.141853509 seconds) and formatting gate. The independent
copied target shares no writable inodes with the old target; all 9,173 sampled
source files remain unchanged. Actual compiler/provider identities are checked;
the previous fixed-point/provider smoke and three selected crypto runtime tests
are explicitly inherited. This is a cached component validation, not a cold-build
performance result. The final source-map/negative suites pass 248 tests and the
feature/helper suites pass 31. See
[`native-component-gates-6cdea.json`](../../../../evidence/adversarial-system-audit-20261217/native-component-gates-6cdea.json).

### Hepta handoff documentation

The actual Chain producer is `pon-native-exact-packet-observation-v3`, with optional
accepted-task schema 1. Schema 4 is a future contract. Historical HEPLCP04/native
adapter observations have a different Hepta pin. The corrected handoff documents
make these distinctions explicit. The original historical business and local-use
joins passed 24 and 19 tests with their full fixtures; they do not demonstrate a
current Hepta owner installing this candidate and using it in its next normal task.

## Native PoN observation

The clean e343 source was built with Rust 1.95.0, locked dependencies, and its own
TMPDIR/target. The native cost grid contains 48 settings (two materials, three target
levels, eight seeds) with two arms: 96 arms and 576 checks including 96 prechecks.
An independent reader checked all losing nonces, first hits and the actual 512-tile
boundary. The Python/native bridge ran five tests with 88 actual invocations.

For full-rank forged from-zero inputs, the mean construction CPU times for target
bits 1/4/8 were 17.84/24.07/52.12 microseconds; raw-first rejection was about
214.1 microseconds. Adding the separately observed precheck gives receiver/attacker
ratios 12.81/9.51/4.39. Each row contains eight fixed samples. Every forged transcript
was rejected; none acquired VerifiedWork. Repeated arithmetic-cache rejection around
15.5 microseconds is not a bound for fresh challenges or normal node admission.

The default crypto lib suite passed 231 tests, zero ignored. This includes actual
ML-DSA work but does not cover the feature-gated SLH/OpenSSL runtime. These component
observations are neither WAN TPS nor a lower bound on an optimal adversary.

The 61e9 candidate also executed three of the nine original native root tests
against the actual static OpenSSL 3.5.9 provider: real ML-DSA-87/SLH-DSA-SHA2-256s
sign/verify, joint message/domain mutation refusal, and family corruption or a
missing family refusal. Each selected run passed one test, ignored none, filtered
eight, and passed the original strict result reader. It was not the full suite or
an independently isolated SLH wrong-message experiment. The source interval was
unchanged across 9,170 files. See
[`native-component-gates-v37.json`](../../../../evidence/adversarial-system-audit-20261217/native-component-gates-v37.json).

The additional ingress review follows 17 unchanged source files from public V3
to the full replay verifier. A fresh forged trace is conditionally reachable on
an ordinary unowned Node only after caller authentication, separate body-bound
admission work, context checks and the shared grant/queue/CPU gates. The default
256-entry/30-second exact negative cache suppresses identical failed statements;
fresh statements still pay the original admission and resource controls. The
local cost ratio therefore does not establish remote denial of service. The
complete source chain and unmeasured conditions are retained in
[`ingress-cost-reachability.json`](../../../../evidence/adversarial-system-audit-20261217/ingress-cost-reachability.json).

Existing retained from-zero TCP tests use 8-bit admission, while the development
default is 16 bits. None was relabelled as a default16 measurement. End-to-end
default16 cost and honest service under sustained pressure remain open.
A separate preregistered default16 experiment reached preparation only before
automatic safety review stopped the action for `possible cybersecurity risk`.
No Rust build, receiver process, native sample or request ran; both adversarial
and honest request counts are zero. There was no retry or alternate execution.
The evidence summary retains this execution boundary and the measurement gap.

## Exact finite-work cost and noise refinement

The [finite-work specification](FINITE_WORK_PROFILE_COST_AND_NOISE_V1.md) derives
operation counts from the unchanged `pon_work.rs`, with an independent source
review. For N=64 and R=8, a successful scalar-reference evaluation uses
`N^3 + 6 N^2 R = 458752` matrix-operand multiplications, 1.75 times one dense
product. A late invalid trace that reaches the end of full replay uses
`N^3 + 2 N^2 R = 327680` before refusal and skips the correction products.
These are exact source-level counts under their path conditions, not instruction
counts, timings or optimal adversarial lower bounds.

The actual cached producer must be counted separately: `PreparedTask::new` pays
`N^3 = 262144` once, and each completed `prove_with_progress` challenge pays
`N^3 + 2 N^2 R = 327680`. Across M completed challenges of one fixed task, the
amortized matrix-product ratio is `1.25 + 1/M`. Repeated challenges are not M
different useful mathematical outputs. Hashing, rejection sampling, modular
arithmetic, memory, serialization, target search, authorization and network cost
are excluded. The transcript hashes 131,120 bytes before padding, including its
domain and challenge; this internal stream does not increase the 49,188-byte wire
proof by that amount.

For a fixed 8-by-8 tile of the rank-eight noise product, an ideal fresh random
oracle and successful canonical rejection sampling give independent uniform square
factors. Write `phi = product(j=1..8)(1-q^(-j))`, with q=4294967291. A uniform
square matrix is invertible with probability phi, while this product tile is
invertible with probability phi squared. Hence its total variation distance from
a uniform square matrix is at least `phi*(1-phi)`, approximately
`2.3283064392492e-10`. This is a marginal refinement obstruction to an exact
uniform-noise substitution, not a forgery, a profitable shortcut, a 32-bit
whole-system security claim, or an error upper bound for a security reduction.
Different tiles share factors; the marginal result does not establish joint
independence. Adaptive challenge/tile selection requires another analysis.

The actual reference enumerated 659,624 matrix pairs across seven small prime-field
cases. A separate implementation used rank-stratified exact counting; all seven
total-variation and event fractions matched. At q=2, r=3 the total variation is
3759/16384, strictly greater than the event lower bound 903/4096. The actual-field
lower bound was recomputed independently using exact arithmetic. These completed
mathematical experiments establish the stated finite claims; they do not qualify
the PoN work relation. Source and result hashes are retained in
[`finite-work-profile-review.json`](../../../../evidence/adversarial-system-audit-20261217/finite-work-profile-review.json).

## Availability theorem and experiment

The separate [conditional specification](CELL_AVAILABILITY_CONDITIONAL_BOUND_V1.md)
derives the exact hypergeometric missing-set detection formula and the largest-domain
placement criterion. A 4,096-chunk model with one fixed missing chunk requires 4,092
distinct uniform samples for 99.9% single-observation detection. RS(6,4) on three
domains with a 2/2/2 nonreplicated placement tolerates any one domain failure, not any
two. A three-domain layout tolerating any two failures needs at least 12 distinct-index
physical placements; the ideal coding payload is at least three times the data size.

The fixed reference verifies 284 sampling identities, four domain DP/enumeration
comparisons, joint-stripe identities and eight minimal sample thresholds. A separate
implementation checks 505 finite sampling cases and all 729 six-shard/three-domain
assignments. Colab output retrieved through HeptaRuntime is byte/JSON consistent with
the local output. The stable result digest is
`0ab3eb7f8f3888f7fdb9bc3543459accaa675f5e7fd0d4521d29504ffe3232eb`.

This is finite conditional mathematics. Domain labels do not prove independence,
sampling does not prove continued retention, and all probabilities require their
selection-order and failure assumptions. Cloud artifact retrieval and runtime/reservation
cleanup are tracked separately in private operational evidence, not used as protocol facts.

## Architectural judgement and still-open acceptance gates

Preserve immutable complete-version graphs, actual tensor/metadata verification,
bounded owners, failed/cancelled cost accounting, complete readback and local authority.
Separate ordering/settlement, task-specific correctness/utility evaluation, large-content
availability, and local installation/execution. Put small commitments on chain and
verified model payloads in the content plane. A content root, work result or evaluator
signature cannot replace the original owner's current authorization.

The following remain open and are not closed by this patch:

- The complete PoN relation's adversarial cost, preprocessing/hardware advantage,
  effective work fraction, quantum query model, and the 13 joint safety/liveness obligations.
- Current-pair Hepta task/update/holdout/content/chain/original-owner/next-task execution,
  including actual net NDU and non-additive Cell interactions.
- Independent operators and failure domains, initial and sustained whole-version
  availability, repair under withholding, and real multi-host cold-load goodput/tails.
- All authority routes, old roots, revocation, backup and recovery under an explicit
  postquantum lifecycle model; the presence of ML-DSA alone is insufficient.
- New qualification for changed HIA/workspace inputs. Old CHB1/Worker/ARM frozen
  source records must retain their meaning; modifying historical expected hashes
  is not a substitute for executing the proper current version.

Prism, Bitcoin-NG and GHOSTDAG offer different PoW ordering/data separation ideas;
Narwhal/Tusk and Mysticeti offer relevant BFT data/ordering designs under their own
membership assumptions. None directly converts heterogeneous training scores into
permissionless consensus security. The ESA 2026 matrix PoUW construction retains an
explicit optimal-security conjecture and needs an actual finite-instance refinement.

## Reproduction and scope

The [audit evidence summary](../../../../evidence/adversarial-system-audit-20261217/summary.json)
records source identities, command scopes and remaining gates. Native raw logs and
large original experiment records are retained in the user's audit evidence bundle.
Useful local entry points are:

```sh
bash scripts/project-preflight.sh
python3 -B scripts/pon_cell_availability_reference_v1.py
python3 -B scripts/pon_finite_noise_reference_v1.py /tmp/trnm-finite-noise-output.json config/pon/fixtures/pon-finite-noise-preregistration-v1.json
python3 -B scripts/ci/test_pq_lifetime_current_v2.py
python3 -B scripts/ci/test_pq_lifetime_composition.py
python3 -B scripts/ci/test_hash_use_contract.py
python3 -B scripts/ci/test_pq_authority_effect_register.py
python3 -B scripts/ci/test_pq_root_dependency_register.py
python3 -B scripts/ci/test_pq_chain_claim_guard.py
python3 -B scripts/ci/test_authenticated_suite_count.py
python3 -B scripts/ci/test_prepare_hia_component_environment.py
```

The full-source guards also require their actual retained fixture files. A sparse
checkout missing those bytes is an environment failure, not permission to fabricate
fixtures, remove checks, or treat historical outputs as a current execution.

## Follow-up to published 4656 and 04d074

The two published increments retain their original evidence identities. Subsequent
CI logs expose additional current-observation drift and historical qualification
gaps; their failures are not erased by the preceding component results.

### Current QROM source correspondence

The failed current lanes correctly reject three stale selected-input identities:
the zkVM host lock, workspace lock and workspace manifest. The reviewed current
map now binds their actual bytes, with the same 148 local inputs, seven crate
roots, eight literal includes, exact per-file bounds and 2 MiB cap. The dependent
lifetime, profile, upstream and route maps and independent descriptor pins are
updated together. Old-map and old-descriptor refusal controls remain active.

The [December 17 source observation](../../../../evidence/pon-w1-qrom-semantics-current-20261217/README.md)
preserves all three November reports. Its only JSON difference from November 14
is the host-lock provenance digest. That host delta includes real third-party
Ed25519, Curve25519, Fiat Crypto and SHA2 dependency changes. Only the six selected
RISC Zero package identities are unchanged; `whole_cargo_graph_verified=false`
remains explicit. There is no new guest build, receipt verification or dependency
security qualification, and the affected proof profile remains withdrawn.

The original named implementation and closure commands pass 79 and 110 tests.
The final profile, upstream, route and hash-use suites pass 39, 14, 28 and 33.
These commands overlap; their counts are not a sum of unique tests. The initial
profile result of one failure and one error is retained; its independent descriptor
expectation was corrected after reconstructing the exact single-field difference.
See [current source controls](../../../../evidence/adversarial-system-audit-20261217/current-qrom-controls.json).
The sixteen previously validated native implementation/CI inputs remain unchanged.
The final combined source gates and later remote CI are separate observations.

### Current Hepta artifact payload execution

At Hepta `215ae819345d0211b512edcbfbe59a03176ee4b8`, the original locked/offline
`just test` recipe and nextest local profile execute five selected artifact payload
tests: five pass, none fail or are selected-skipped, and 149 unselected tests are
filtered. All 10,561 materialized Git files retain their exact bytes and modes.
The actual command takes 12.087981 seconds including compilation; the selected
test bodies take 0.030 seconds. Dependency-cache reuse is explicit.

These tests execute real local CAS, signing, file-backed consumption and recovery
with synthetic payloads/OPE rows. They do not execute a model or close current
Chain FinalUse. The first missing-just failure and a later JUnit-location reader
correction remain separate; the tests were not re-run to correct that reader.
See [the exact command and result](../../../../evidence/adversarial-system-audit-20261217/hepta-artifact-payload-tests.json).

### Historical HIA qualifications versus current execution

The two [read-only HIA CI investigations](../../../../evidence/adversarial-system-audit-20261217/hia-ci-failure-review.json)
retain their original logs. The ARM64 job passes six static controls, then rejects
the current `cell.rs` against its historical source identity; its current 553-row
native comparison does not run. CHB1 executes one original Rust test (1,000
filtered) and the actual E3 bootstrap, then rejects the current Rust subtree before
native frame consumption. Both predicates already fail at e343. This locates the
observed failure, but does not qualify unexecuted current paths. The separate
x86_64-only target restriction is another ARM obligation.

Historical lock/graph identities must retain their meanings. A versioned current
qualification must execute the original behavioral and rejection domains on the
actual current graph; changing an old expected digest or removing a runner is
not that execution. Actual current execution failures must also be investigated
separately from these pre-execution source refusals.

### Whole-matrix noise cannot use the small tile distance

The [exact marginal theorem](FINITE_WORK_PROFILE_EXACT_NOISE_V1.md) applies to a
fixed square tile. For the full current noise matrix, write `E=L R` with
`L` of shape 64-by-8 and `R` of shape 8-by-64. Every output has rank at most eight.
There are at most `q^(64*8+8*64)=q^1024` factor pairs and hence at most that many
possible outputs, while a uniform 64-by-64 matrix has `q^4096` possible values.
For the event that the output belongs to this support, the product law has
probability one and the uniform law has probability at most `q^-3072`. Therefore
their total variation is at least `1-q^-3072`. This conservative support bound
does not claim to be the exact joint distance.

Thus a tiny single-tile distance cannot justify a uniform independent full-noise
replacement. It also does not supply a cheap complete-transcript forgery or refute
a hardness conjecture that explicitly uses low-rank correlated factors. Optimal
work, adaptive selection and the complete public protocol remain separate open
questions.
