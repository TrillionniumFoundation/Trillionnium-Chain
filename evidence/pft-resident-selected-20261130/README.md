# PFT model residency under the actual selected-owner guard

This candidate extends the research selected readout on exact parent
`1bed30a590cfd3b73a0bfb5b731d38cbba355bdd` (#1045). It does not describe
protected main, authorize activation, or qualify a trained foundation model.

## Change and boundary

`PftResidentSelectedReadoutV1` retains one immutable checked model. Its explicit
capacity is 8 through 262,144 bytes of retained FP64 weight payload. Fixed
validated descriptor metadata, per-request tensors, JSON parsing, allocator
overhead and whole-process RSS are outside that payload count. The original
16 MiB candidate/input parse limits remain. Multiple resident objects still
need an external aggregate resource owner.

Every prediction calls the actual `CellAdoptionOwnerV1` selected-manifest guard.
The original SQLite writer reservation, audit/CAS comparison, current catalog,
execution binding and caller live checkpoints remain in the execution path.
The complete supplied candidate bytes are hashed against the actual selected
manifest on every call. Neither a path nor a file timestamp can create a hit.
The retained model must match the complete typed descriptor, parent and
objective. Each request reparses and validates fresh feature bytes, source,
request, row identities and little-endian numeric pins.

The object retains no input, request, owner snapshot, execution identity,
permission or live decision. An error clears the resident model. Switching
models releases the old model before loading its replacement. The output
contains a numerical observation and fresh selection metadata, with no model
handle or authority. The original `predict_selected_pft` function and its
public error enum are byte-for-byte identical to the parent. Capacity refusal
uses the existing `Numeric(Capacity)` error, preserving external exhaustive
matches against the original public enum.

Four native control methods add actual SQLite owner reopen, new requests,
model/input pin mutations, byte corruption, payload-cap refusals, all ten live
refusal points in the small fixture, execution mismatch, competing adoption
while the original guard is held, different selected weights and rollback.
The original 37 PFT methods are retained. Changed weights in a cache-control
fixture demonstrate selection behavior; they are not a trained-model claim.

The new example modes are `predict-repeat` and `predict-resident`; the original
`init` and `predict` modes remain. Repeated observations use the fresh
`trnm-pft-repeated-selected-observation-v1` namespace. No signed or stored
protocol namespace, work threshold, release claim or permission is relaxed.

## Validation

| Exact final-source check | Observation | Scope |
| --- | --- | --- |
| Original Node PFT suite plus four controls | 41 passed, 0 failed, 0 ignored; 1,608 other tests filtered | Actual locked workspace, explicit test debuginfo/incremental profile |
| Historical selected-owner example | Build passed | One final executable for both cost arms |
| Strict Clippy | Passed with `-D warnings` | Node library, test targets and historical example; original dev arithmetic, explicit debuginfo/incremental environment overrides |
| Entire workspace formatting | Passed | `cargo fmt --all -- --check` |
| Current source correspondence | PASS / HOLD, all 2,647 paths checked | No qualification flag changes |
| Original fixed source-metadata controls | 131 passed, no skips | 18 + 113 original named methods; `PASS_METADATA_ONLY` |
| Embedded native source inventory | Passed | Original inventory checker |
| Complete repository checker | Passed | Markdown, package, source and contract checks; source remains a dirty candidate |
| Original collector and count contract | 18 collector + 16 contract methods passed | Original 16 gate refusal retained; exact 18 gate acceptance |

Final native test ELF SHA-256:
`4babd333c6236e450e4643497320e11300866dac7d6b452fbf3c59ddb23356c5`.
Final measurement ELF SHA-256:
`72f13f82161e8ba82591c86485eda13817bb134c445e144f3ade7bda0f98547f`.
Native test/build, strict lint and repository receipts retain their actual
commands, source hashes, exit status, elapsed time and observed process costs.


All original failures are retained. The first original-profile attempt stopped
because the sparse checkout lacked the original selected-owner fixture.
After exact restoration, the second original-profile attempt ended in rustc
SIGKILL without a Rust source diagnostic. A build with debug information and
incremental compilation disabled passed 41 PFT methods on the earlier public
error-enum revision. After preserving V1 error-enum compatibility and freezing
the final current source map, two further builds with that same explicit
profile also ended in SIGKILL. These observations are not replaced or silently
classified as successful. Resource pressure was investigated by reclaiming
only owned, regenerable caches; there is no retained kernel OOM diagnosis.

The explicit validation profile retains Rust 1.95.0, the original locked Cargo
graph, every test body, original per-package optimization (including Node
`opt-level=3`), overflow checks and debug assertions. It changes only test
debuginfo to zero and incremental compilation to false. The first final-source Clippy attempt also ended in SIGKILL. Its actual
rustc diagnostic retained debuginfo=2 and an incremental directory despite
the requested command-line profile overrides; a separate clarification records
that discrepancy without modifying the original receipt. Final strict Clippy
passes with explicit inherited environment variables for debuginfo=0 and
incremental=false. Its verbose rustc command confirms those effective options.
Original dev arithmetic options remain, and Node library, test targets and the
historical example are checked with `-D warnings`.
Neither a filtered PFT suite nor metadata controls qualify the whole Node
runtime or the unchanged original-profile hosted gates.

The 131 fixed current/frozen source-metadata controls execute their original
18 + 113 named methods without skips. Their result is `PASS_METADATA_ONLY`.
The actual current-source reader checks all 2,647 declared files and remains
`HOLD`, with every qualification value unchanged. The three CI files below
become reviewed replacements: 2,613 frozen pins, 65 replacements, 34 additions
and the same 2,647-path union. Frozen corpus and guard bytes are unchanged.

Current map SHA-256:
`acddb123b57e66f4b6b9809433ab6778dd2695347e1597cd0d7880a4939d30a0`.
Current Git-blob union SHA-256:
`d75111296243426a5c36e670e21cc227e7b6ad2f8cf1297bb5fd953465c409a4`.

## Fixed comparison and results

The original and resident paths run in the same final executable. Each
condition has 21 pairs, alternating arm order and alternating one/64-call
condition order. Two warmup children per arm and condition are retained
separately: eight warmups and 84 measured children. No slower observation is
excluded and there is no result-driven retry. The common initialization is
retained separately. The earlier executable's complete experiment also remains
in the raw archive; the public error-enum compatibility change requires a
separate final executable experiment.

Both paths use the exact historical 192-by-41 feature matrix and 41-by-3 weights.
The 576 output elements are compared as exact binary64 bytes against the
independently retained exact-sum reference. Every call must retain 772 live
checkpoints (49,408 for 64 calls). Resident payload is exactly 984 bytes in this
case. New requests and changed inputs are exercised by the native controls;
the timing experiment deliberately holds its input and model bytes fixed.

| Calls per cold child | Metric | Original median (ms) | Resident median (ms) | Median change | Median paired change | Aggregate change | Resident faster pairs |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Whole child CPU | 14.796000 | 16.265000 | +9.928% | +2.764% | +18.987% | 8/21 |
| 1 | Whole child wall | 15.825017 | 16.968148 | +7.224% | +2.467% | +17.505% | 7/21 |
| 1 | Selected loop wall | 2.521797 | 2.568238 | +1.842% | +2.326% | +8.474% | 8/21 |
| 64 | Whole child CPU | 169.683000 | 157.262000 | -7.320% | -6.446% | -5.521% | 18/21 |
| 64 | Whole child wall | 170.695142 | 158.442180 | -7.178% | -6.487% | -5.521% | 18/21 |
| 64 | Selected loop wall | 155.222395 | 144.170756 | -7.120% | -6.928% | -6.446% | 19/21 |

The final source shows **no cold-call advantage**. Its one-call median CPU is
9.928% higher and aggregate CPU is 18.987% higher. For 64 repeated readouts,
median whole-child CPU is 7.320% lower, aggregate CPU is 5.521% lower, and
18 of 21 resident pairs are faster. These are descriptive fixed-sample results;
they are not a general speed guarantee. A median-of-paired-ratios and the ratio
of separate medians differ, so both are shown without selecting the better one.
The common initialization uses 32.583 ms of observed child CPU and
38.582977 ms of wall time; it is not included in either prediction arm.
All measured child max-RSS values are 31,240 KiB, which includes the inherited
pre-exec Python image and does not isolate Rust model memory.


The metrics are full **cold-process prediction** CPU/wall and the complete
selected-readout loop. Cold child cost includes owner reopen/audit, actual
selected model readback, input handling, prediction and output. The loop
includes fresh selected-owner transactions, full candidate hashing, input
parsing/checks, arithmetic and repeated-output comparisons. It excludes the
one-time common initialization, Python archive/bundle preparation and compiler
work. Initialization has its own whole-child receipt. `wait4` CPU covers the
observed child; RSS includes the pre-exec process image and is not Rust-only
model memory. Shared-host results are not a hardware, network or system
throughput qualification.

The first call through the new API also removes the original double candidate
parse; only later hits add reuse of the parsed model. Savings therefore combine
parsing changes and residency. They do not measure model training, feature
generation, adoption or an end-to-end user session. A model changed after every
trajectory misses this cache; it cannot inherit a 64-call reuse result. The
original SQLite writer reservation remains held through arithmetic, so this
change also does not establish parallel throughput for one owner.

The earlier executable (`33d660ab089526a25be53402b174eeafc2bcbd536a13d847d4c485c15b99aa76`)
had no cold-child advantage: one-call CPU medians were 14.608 and 14.691 ms
(+0.568%); the median paired ratio was +6.172%, only 7/21 resident calls were
faster, and aggregate resident CPU was +28.978%. Its 64-call CPU medians were
166.522 and 155.068 ms (-6.878%), with 20/21 resident pairs faster. These remain
earlier-source observations and cannot qualify the final source. All outliers,
warmups, output bytes and process receipts are retained.

## Original required-lane count correction

On the exact parent, hosted repository-truth job
[141643555080](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46357076358/job/141643555080)
ran all 18 collector methods successfully, then refused because the lane still
required 16. The raw job log is retained. The required lane and its independent
contract literal now require exactly 18. Existing count-refusal controls for
0, 13, 14 and 15 remain, and 16 and 17 are now refused as incomplete counts.
The unchanged collector executed 18 methods; the postwin contract suite
executed 16 methods; the full source-contract checker exited zero. These are
the exact count/contract results, not a claim that all other required or
prospective-merge jobs pass.

## Reproduce the scoped observations

Use the pinned Rust 1.95 toolchain and the unchanged lockfile. These commands
retain the explicitly different validation profile; they do not overwrite the
repository profile or disable original assertions:

```bash
cargo --config profile.test.debug=0 --config profile.test.incremental=false \
  test --locked --manifest-path trillionnium/Cargo.toml \
  -p trnm-pon-node --lib pft_ -- --nocapture --test-threads=1

cargo --config profile.test.debug=0 --config profile.test.incremental=false \
  build --locked --manifest-path trillionnium/Cargo.toml \
  -p trnm-pon-node --profile test --example pft_historical_selected_readout

CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0 \
  CARGO_PROFILE_DEV_INCREMENTAL=false CARGO_PROFILE_TEST_INCREMENTAL=false \
  cargo clippy --locked --manifest-path trillionnium/Cargo.toml \
  -p trnm-pon-node --lib --tests --example pft_historical_selected_readout \
  -- -D warnings

python3 evidence/pft-resident-selected-20261130/measure.py \
  --repo "$PWD" --executable /absolute/path/to/pft_historical_selected_readout \
  --output /absolute/new/observation-directory
```

`measure.py` requires Python with NumPy only for the original bundle helper.
It verifies the retained archive and four independent data pins before native
execution, writes a fixed plan, rejects changed outputs/checkpoints and retains
failed children without retry. The raw archive preserves both complete experiments, each original stdout/
stderr and process receipt, final and failed validation attempts, original
source-restoration receipts, earlier ELF source bytes, the original hosted
count refusal and the existing CI count controls. `RAW_MEMBERS.json` pins
each archived file. `MANIFEST.json` pins all deliverable files except itself.
Earlier ELF bytes remain in the local work record and are not placed in the
repository archive; their independently retained hashes and recovered-source
comparison are explicit. No earlier observation qualifies the final source.

## Unclosed system obligations

The supplied data is historical synthetic-source research material. There is
no live-user trajectory collection, consent verification, product feature
producer, independent efficacy evaluation or useful-learning reward here.
The existing original Hepta consumer, resource/withdrawal and FinalUse owners
remain required around external effects. Current-source correspondence does
not prove a complete runtime dependency graph, PQ security, consensus credit,
settlement or production readiness. The selected-readout API remains a bounded
candidate component; these observations do not replace those obligations.
