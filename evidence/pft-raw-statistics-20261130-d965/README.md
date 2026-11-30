# PFT raw statistics relation and recovery record

This continuation adds a numerical relation missing from the existing PFT
normal-equation reader: every supplied Gram, RHS and yTy entry is independently
checked against supplied, separately pinned feature and target rows. The new
relation and the original normal equations must hold for the same existing
hcsn-pft-readout-research-v1 candidate, complete contribution head, contract and
weight bytes.

## Execution-environment interruption

The first implementation and its local validation completed before the scratch
execution environment became unavailable during the final Git status read.
Those original complete logs and the 35-file local evidence directory could not
then be retrieved. This recovery does not fabricate replacement copies of those
logs or relabel summaries as the original receipts.

The reader, test suite, fixed profile and historical runner were recovered from
complete tool records and a separate reviewer's retained test-source excerpt.
The pre-interruption development-plan text was recovered byte for byte: Git blob
81f82423269bed0e8424e44a288b1b99c61926f3 and SHA256
7af507ed226258c226fc5814bf29c06f2995db33a35ba2768c3c89649a0e5308.
The corresponding old current-source map was also reproduced exactly before the
explicit recovery note was added. The paired workflow matches its original
observed changed blob e37359dc8e3ecd4b6242e1b0f36fc64d512c129e.

Recovery uses a new isolated checkout on the configured operator host rog,
created under /tmp/chain-training-audit-20261130-d965-recovery. Its preflight
passed against the same #1047 baseline. The raw reader's recovered SHA256 is
209f53dfe0a62292601f158150ce77d45b35b11f96a779a219bcec80206d4301.
The original new-file hash was not available for an independent byte-equality
claim; fresh tests and GitHub CI are therefore required for recovered code.

The first recovery run executed all 67 PFT methods: the new 17 methods and the
other available methods passed, while the 12 retained reference-consumption
methods failed because their historical fixture directory was absent from the
sparse checkout. The first 110-method development run had 69 errors; inspected
traces showed missing fixture directories, while owned-process and several
identity/artifact controls passed. These are
recorded preparation failures, not passing suites. A fixture-restoration and
retest request subsequently timed out at the MCP boundary before a job identity
was returned; it must be reconciled using the same request key rather than
duplicated. Subsequent remote file reads encountered SSH connection closures.
The GitHub continuation preserves reviewable source independently of that host.

PRE_INTERRUPTION_OBSERVATIONS.json and RECOVERY_OBSERVATIONS.json are explicitly
summaries of observed tool results. They are not reconstructed raw test logs.
Fresh CI or remote receipts added later must retain their own source identity,
attempt and scope.

## Interface and numerical rule

The entry point is
scripts/pft_raw_statistics_readback.py::verify_raw_statistics(candidate_raw,
contributions_raw, raw_shards_raw, expected). Its CLI takes those four files and
a fresh receipt path; existing receipts are never overwritten.

The new trnm-pft-raw-feature-target-shards-v1 bundle contains the existing
contract, feature-program, normalization and time-semantics pins. Every shard
carries its original batch ID, source label, ordered sample IDs, features[n,d]
and targets[n,m]. Expectations contain a separately retained raw-bundle hash
and the unchanged original normal-equation expectations.

The immutable profile is config/pon/pft-raw-statistics-profile-v1.json, SHA256
4696492b296826750d874b20f5bbe77023ecb3f0440a96918e232fbabeb51600.
It sums rounded binary64 products with math.fsum and compares each statistic
against an outward-rounded gamma(2*n+4) times the sum of absolute rounded
products, with unit roundoff 2^-53. Both triangles of Gram and yTy are checked.
A zero product norm permits only an exactly zero statistic. The profile covers
ordinary binary64 rounded-product/reduction-order behavior in its admitted
domain; it is not a guarantee for every BLAS or quantized implementation.

Duplicate JSON keys, NaN/Infinity, exponent overflow, nonzero literals that
underflow to zero, Boolean numeric entries, subnormal intermediates and product
overflow/underflow refuse. Limits are 64 MiB of raw JSON, 4.5 million numeric
inputs and 32 million raw multiply terms. The old independently bounded
normal-equation check executes separately; its cost is not part of the raw
multiply budget.

## Actual pre-interruption observations

The original local controls passed 17 new methods, 67 combined PFT methods,
110 development methods, 171 current-binding/security methods and 35
joint-consensus source methods. The current-source reader checked all 2,647
declared files, reported correspondence true and retained qualification HOLD.
The unchanged repository checker passed after real dependency hydration:
26 packages, 1,642 Rust files, 27 dependency edges and 6,647 local links.
Cargo 1.95 formatting passed. No native project Rust test or native learning
execution was performed by this continuation.

The original 192-row historical material also ran against seven fixed controls
before the interruption; all seven expected outcomes were observed without
changing the comparison profile. For 41 features and three outputs, all 6,724
Gram, 492 RHS and 36 yTy entries matched. The original backward error was
2.6017614920815547e-17.

| Fixed case | Observed pre-interruption result |
| --- | --- |
| Original candidate and packets | Both relations passed. |
| Reverse only targets in shard 0 | 120 RHS entries differed; Gram and yTy matched. |
| Change one feature by +0.25 | 81 Gram and three RHS entries differed. |
| Reverse sample IDs | Sample identity/order refused. |
| Remove one packet | Incomplete declared head refused. |
| Change one RHS entry by +1.0 and re-solve | Old normal equations passed at 3.260649142673792e-17; raw relation rejected exactly one RHS entry. |
| Jointly reverse x/y while retaining sorted labels | Both aggregate relations passed; row authenticity remained unproved. |

Modified controls deliberately receive test-only replacement input pins so that
they exercise the relation beyond hash rejection. A real submitter is not
authorized to replace independently retained expectations. The joint-permutation
case demonstrates an invariant of aggregate statistics, not authentic sample
identity.

The original raw export was 163,445 bytes, SHA256
7218564c822db142335c2e3dfd67b385cb9b9ca8367df0d8ccc42147143791dc.
The observed first combined-reader call took 127,124,305 ns on the lost local
host, including its old normal-equation check. That is verification cost only.
The inherited November 29 feature forward was not rerun and these timings do
not establish training or inference acceleration.

## Pinned original material and reproducibility

The unchanged original candidate has SHA256
001f322da2ac470f83a9e502971b79e47c0dca3baa9211fc4abd10ba10b115ae.
Chain's existing causal-feature archive has SHA256
f12a40f396c0232f9fbab7551dc35d25d0e2753dc062fa0b9a8a7c158c6860ea
and retains four original feature/target shards of 16, 32, 48 and 96 rows.

Hepta commit 86764a957796442e92b996d630c3465d538c0f8a retains
qualification/hcsn_closure_20261124/pft_online_regression/stored_relations_20261129/paired-cost-evidence.tar.gz,
SHA256 2b40b4764f0f12a06ddf5a7b006703dcb4d6c1e90e90517317f087ff9811b2ab.
Its INPUT.json is SHA256
bdb9575e6e4a00a97256b8d6b607bda129c8097266b1d6fa89dac9a5dd761c68.
Rendering its packets with original sorted keys, two-space indentation and
final newline recovers the exact 237,851-byte CONTRIBUTIONS.json, SHA256
75a5cbda912db7841e70227c1f197f14163bd3be048d759d3bd67f8b22575d20.
This matches the independently retained November 28 normal-equation expectation.
These candidate/shard/contribution bytes were successfully recovered and pinned
again on rog before its later SSH read failures.

The per-row sample ID is the canonical digest of
[original_train_cache_sha256, shard_index, row_index]. The exporter sorts IDs
while moving their feature and target rows together. The restored runner fixes
all seven cases before verification and creates new result files exclusively:

    python3 -B evidence/pft-raw-statistics-20261130-d965/run_historical_relations.py \
      /path/to/extracted-causal-feature-archive \
      /path/to/HISTORICAL_CONTRIBUTIONS.json \
      /path/to/fresh-output-directory

The runner opens neither final-test data nor a model/teacher, and does not
execute feature generation, training, native adoption or payment.

## Structure coverage and remaining system obligations

The baseline is Chain #1047 commit
65ab5d608a259b3f51c0e06f868d76dd067e5a09, tree
7c2e758d33905b858fa28f3e2b089498e9fbe79c. Its complete Git tree enumeration
contained 42,271 files, including 36,595 evidence files and 5,071 files under
the six source/config/test prefixes. STRUCTURE.json preserves those observed
counts. MODULE_COVERAGE.json is a fresh projection of the pinned maturity
register. All M00-M17 modules still declare product integration and independent
acceptance false. This is complete structural inventory with focused boundary
review, not completed line-by-line review of the entire repository.

The new primitive proves consistency only with the supplied numerical rows.
Authentic authorized user/source trajectories, feature execution, independent
future-task gain, retention, live Cold/Adopt/FinalUse authority, complete cost,
copy/Sybil resistance and useful-work settlement remain separate obligations.
Archived consumer/payment joins do not authenticate current owner state.
Consensus common-prefix/growth/quality, full resource cost, public ingress/WAN
fairness and physical recovery retain their existing unqualified states.
No successful report grants a native payment, consensus credit, production
activation or foundation-model qualification.

### Fresh recovery receipts and generated inventory

The isolated rog recovery produced a new authoritative seven-case historical run
(job 1a22eacab95-4d5a-205, exit 0). All seven expected outcomes were observed
against the original candidate, contribution and raw-row pins; source hashes
remained stable. Complete fresh JSON receipts and the fixed-case manifest are
retained under recovered-historical-run-v1/, independently of the lost original
local receipts. The original verification took 74,774,722 ns of process CPU in
this new run, including its normal-equation check. This is a readback cost,
not a training or inference speed measurement.

The formerly uncertain fixture-retest request was not replayed. Its RESULTS.json
and both complete logs were subsequently recovered under recovery-tests-v2/:
67 PFT tests passed, while 110 development tests had 11 missing-fixture errors.
The durable controller job identity remains unknown. In contrast, the complete
GitHub checkout at a95502fad6101ea4b4097f65ec4085c61725489c actually passed all
110 development tests and all 67 PFT tests, including the new 17, in run
46531323813. GITHUB_ACTIONS_OBSERVATIONS.json records that exact commit and job.

At the same commit, the 131 current-source controls and all 2,647 declared-file
correspondences passed, but run 46531323807 failed its generated-inventory stage.
The new profile had been omitted from distributed_source_inventory.rs. Running
the unchanged generator added exactly one seven-line entry; the unchanged
--check then passed (job 1a22eb0ebef-4d5a-207, exit 0). Its generated bytes have
SHA256 db64ebc2299567f144f6303689732df056aea62a7abb8bd5c3ab2684ec43c232.
The current-source map is updated for those actual bytes. Neither the original
failure nor the earlier passing job is promoted to final-commit CI acceptance;
the amended commit must be checked separately.
