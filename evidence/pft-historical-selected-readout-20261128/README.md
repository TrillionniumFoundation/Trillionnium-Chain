# Retained historical PFT data through the original selected readout

This observation checks whether an actual retained Hepta training candidate and
its original cached feature rows can pass the Chain content cache, adoption
owner, cold reopen, selected-manifest fence and native PFT arithmetic. It also
retains the original failure that prevented this path from accepting those
bytes. Production FinalUse, payment, consensus credit and activation remain
false. After the narrow parser repair, the actual cold process produces 576
binary64 outputs that exactly match the specified reference bytes. All 37 PFT
controls pass, including all 34 pre-existing controls and the three new
regressions. Changed-file Rust formatting and strict library/example Clippy
also pass. These are measured package observations; 1,606 other library tests
were filtered out.

## The concrete defect

The bounded native JSON parser originally delegated decimal-to-binary64
conversion to the default `serde_json::Number` path. For the 123 retained
weights in this candidate, that conversion changed 15 IEEE binary64 values by
one adjacent representable value. For example, the original decimal token
`-0.049923862734365276` must reproduce bits `bfa98f9edb77dae8`; the original
parser returned `bfa98f9edb77dae9`. The unchanged original weight-byte digest
therefore refused the model.

The repair retains the original JSON syntax validation, allocation bounds,
duplicate-key checks and integer classification. Floating tokens are converted
from their original decimal text with Rust's `f64` parser before constructing
the numeric value. No Cargo feature, wire schema, candidate bytes, comparison
pin, matrix policy or arithmetic implementation is changed. This corrects the
loader's interpretation of an already specified binary64 format.

The added regression controls cover negative and exponent spellings, signed
zero, both directions of ties-to-even, finite normal bounds, integer type
boundaries, malformed syntax, subnormal refusal and all 123 original weight
bytes. With the original parser and those controls, 35 of 37 PFT tests passed
and two failed: the decimal-bit control and the exact historical candidate.
All 34 pre-existing PFT controls passed in that baseline. The original native
example independently completed initialization and adoption, then a separate
cold prediction process refused with `Loader(Pin)`.

## Exact data and scope

| Item | Retained identity |
| --- | --- |
| Hepta source base | `b19f3f94e5985e0cabdd3f9a4b2bd6c95952dff5` |
| Original archive | `qualification/hcsn_closure_20261124/pft_online_statistics/historical/historical-evidence-compact.tar.gz` |
| Archive SHA-256 | `f82a4f8d93ee940dff82c2c06a5c9492348bf6f589ae594d538aa40d42f79b28` |
| Candidate member | `runs/attempt-1/historical/n8-s17011/forward-candidate.json` |
| Candidate SHA-256 | `001f322da2ac470f83a9e502971b79e47c0dca3baa9211fc4abd10ba10b115ae` |
| Weight-byte SHA-256 | `3ec311f81f5323c74e114e6433813b5dbc8ea90a3dc3d191bde48f42fa42f022` |
| Contract SHA-256 | `c9312e832c0cbbe661a83f382ab02b210e703e9fa4db9be45067958e36f26a53` |
| Dimensions | 192 original rows, 41 input features, 3 outputs, 4 original shards |
| Model family | `hcsn-pft-readout-research-v1` |
| Numeric profile | `trnm.pft.binary64-rounded-products-exact-sum-rne.v1` |

[HISTORICAL_CANDIDATE.json](HISTORICAL_CANDIDATE.json) contains the exact 6,330
original bytes. These are actual retained training outputs from historical
synthetic-source HCSN tasks. They are not real user trajectories. The prediction
rows come from that same training cache, so the observation is an integration
and numerical correspondence check, not an independent usefulness evaluation.

[prepare_bundle.py](prepare_bundle.py) checks the archive, candidate and four
shard identities, preserves the original candidate bytes, verifies the original
normalization and frozen-time identities, and checks the candidate against an
independent augmented least-squares calculation. It does not retrain the
candidate. It records the original shard order and row identities, generates
the exact feature packet, creates the TCV1/TCM1 data and content chunks, and
retains the compiled executable's actual file digest.

The original feature-program digest is retained. The raw neuronal-state cache
is not replayed, and the original feature program is not executed here. The
environment closure explicitly declares an observation of the research
executable, not a complete qualified runtime dependency closure.

## Execution boundary

The [native example](../../trillionnium/crates/trnm-pon-node/examples/pft_historical_selected_readout.rs)
uses the original `CellStoreV1`, `CellAdoptionOwnerV1` and
`predict_selected_pft`. Initialization verifies actual content manifests and
chunks, observes the exact candidate, and records a research-only adoption.
Its returned recovery floor is retained outside the owner's SQLite database.
A different process reopens that same owner against the retained floor,
reassembles the candidate from the verified cache, and performs prediction
inside the original selected-manifest writer fence.

The original caller resource callback remains inside numerical work; this
example uses it for a bounded deadline. It does not stand in for the original
Hepta request/permission owner or authorize an external effect. The returned
prediction has no FinalUse or payment authority. The comparison policy's
network, consensus, scope and review labels identify this local research
experiment; they do not authenticate a deployed node or independent reviewer.

## Reproduction

The complete observed commands, compiler/profile, original failures, source
digests and process identities are retained in
[OBSERVATION.json](OBSERVATION.json) and the
[raw observation archive](native-observation-decimal-v1.tar.gz).
[LOCAL_ATTEMPTS.json](LOCAL_ATTEMPTS.json) preserves the preceding failed local
builds, the decimal-conversion probe and the original uncertain launch receipt.
The recorded build uses Rust 1.95.0, the unchanged locked dependency
graph, disabled debug information and incremental compilation, and two build
jobs. It is a bounded package observation, not a whole-workspace CI result.
The private SQLite I/O qualification profile is explicitly unqualified; the
PFT owner and content-cache APIs exercised here use their original guards.

Run the repository preflight first. Build the named example from this source,
then provide the separately checked Hepta archive to `prepare_bundle.py`:

```text
bash scripts/project-preflight.sh
cargo +1.95.0 build --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --example pft_historical_selected_readout
python3 evidence/pft-historical-selected-readout-20261128/prepare_bundle.py --archive HISTORICAL_ARCHIVE --executable NATIVE_BINARY --output NEW_BUNDLE_DIRECTORY
```

Retain the SHA-256 of `expectations.json` independently. Call the binary in
`init` mode with the bundle, a new state-directory path and that digest. Retain
the returned `external_recovery_floor_hex` outside the database. Call `predict`
in a separate process with the same paths and digest plus that floor. Compare
the decoded `prediction_f64_le_hex` bytes with `reference-exact-sum.f64le`.
Existing state or output directories are not overwritten by the preparer or
initialization path.

The NumPy BLAS reference is recomputed from the same original data on the
execution host, whose NumPy version is recorded. It is not a retained result
from the historical training machine. A normal BLAS dot product may differ in
low bits from the explicitly specified rounded-products/exact-sum profile;
the observation reports byte differences and sign-decision differences
separately. Here, 501 of 576 values differ in low bits, the largest absolute
difference is `8.881784197001252e-16`, and no sign decisions differ. The original
candidate and feature packet are byte-identical before and after the repair.

## Remaining integration work

This observation closes the concrete serialization/readout obstruction for the
retained historical candidate. Live request capture, current permission
and resource leases, execution of the original causal feature/state program,
independent candidate evaluation, original Hepta FinalUse and effect commit,
and payment-owner reconciliation remain separate required boundaries. The
existing int257 useful-relation proof is not a proof of this FP64 PFT readout.
Nothing in this observation qualifies a foundation model or a consensus reward.
