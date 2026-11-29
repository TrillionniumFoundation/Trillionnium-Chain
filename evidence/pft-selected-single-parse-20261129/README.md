# Selected PFT candidate reuse: retained negative cost qualification

## Decision

**This experiment does not demonstrate a reduction in complete cold-process cost.**
The selected-readout loop became about 1.55% faster by the median of the two arms,
but the complete child CPU and wall-time medians increased. The Rust change is
retained as experimental patch input. It is not installed by this evidence package,
submitted as a production repair, or used to close a performance blocker.

The unchanged baseline is Chain commit
`9c1d9e310caf7ce859b374965f4debcd83d78938`, the semantic-receipt branch in PR #1035.
This is an experimental branch, not Chain `main`. No model training was performed.
The independent four-second service-pressure acceptance failure remains open.

## Complete retained result

There were 21 alternating before/after pairs, with two warmup children per arm.
Each child reopened the real selected owner and performed 64 complete selected
readouts of the same 192-by-41 feature packet and the same 41-by-3 weights. Each
batch kept the same 30-second cooperative deadline; the outer child timeout was
35 seconds. The measurement plan was written after the original baseline pilot
and before compiling or measuring the modified implementation.

| Measured boundary | Baseline median | Experimental median | Median change |
| --- | ---: | ---: | ---: |
| 64 selected-owner readouts, including original parsing, guards, arithmetic and per-call exact-output comparison | 186.301542 ms | 183.411800 ms | -1.5511% |
| Complete cold child CPU, user plus system | 292.050000 ms | 297.059000 ms | +1.7151% |
| Complete cold child wall time | 292.581597 ms | 297.392481 ms | +1.6443% |

All 21 observations in each arm are retained, including slower results. Complete
child CPU summed to 6.242841 seconds before and 6.237405 seconds after (-0.0871%).
Complete child wall time summed to 6.265266033 and 6.276934364 seconds (+0.1862%).
The loop was faster in 14 of 21 pairs; complete wall time was faster in 13 of 21.
`SUMMARY.json` also retains paired ratios, minima, maxima and sums. A favorable
paired ratio is not substituted for the unfavorable cold-process medians.

Every 64-call batch retained all 49,408 live callback invocations.
Every one of its 576 binary64 outputs was compared with the separately retained
exact-sum reference on every call. All predictions were byte-equal. These local
observations do not establish independence, confidence across hosts, an end-to-end
training improvement, or model usefulness.

## Experimental source change

`implementation.patch.b64` stores the complete two-file implementation diff as
base64 text. Decoding preserves the original unified-diff bytes, including the
single-space blank context lines; no whitespace gate is waived. Its decoded
SHA256 is `91419b21408a8a966c05eb81a268dd1993d38e482fac8f2911fa6cda6c603a35`.
The raw archive also retains the original `experiment/implementation.patch`.

Decode and verify before applying or reviewing the patch:

```sh
python3 - <<'PY'
import base64, hashlib
from pathlib import Path
p = Path("evidence/pft-selected-single-parse-20261129/implementation.patch.b64")
raw = base64.b64decode(p.read_bytes())
assert hashlib.sha256(raw).hexdigest() == "91419b21408a8a966c05eb81a268dd1993d38e482fac8f2911fa6cda6c603a35"
Path("/tmp/pft-implementation.patch").write_bytes(raw)
PY
```

The two implementation files are:

- `pft_native_loader_v1.rs` retains the descriptor and owned weight bytes from the
  first selected-manifest inspection in a crate-private, non-cloneable object.
  The object holds the original immutable candidate borrow. Only its descriptor
  can be read outside the loader module; it carries no selection or permission
  authority. Loading consumes it without a second candidate hash, JSON parse,
  nested contract/head parse, or weight conversion.
- `pft_selected_readout_v1.rs` passes that object to the loader while the same
  original SQLite writer fence is held. The original first and second caller
  checkpoints, model-identity refusal, independent input/policy pins, typed numeric
  preparation and final arithmetic checkpoints remain in place. There is no
  cross-request cache or retained executable handle.

The public independently pinned loader continues to perform its original checks.
`regression-tests.patch` adds two controls to the original selected-owner module.
One exercises 32 independent caller pins, profiles and shape fields; the other
checks the original ordering of caller refusal, model identity, byte limits,
profile, JSON and objective refusals. Their comparison uses the public loader.

The exact before and after bytes of all 12 original PFT source files, plus the new
test file, are inside `raw-observations.tar.gz`. `SOURCE_INPUTS.json` provides their
digests, unchanged inputs, actual linked artifact hashes and compiler identity.

## Native validation and its limits

The unchanged original **37 tests passed** before editing. The modified source
passed **39 tests: the original 37 plus the two new controls**. Zero tests were
skipped. The original controls include real SQLite owners, cold reopening,
competing writers, stale selections refusing before a caller callback, and
refusals at the original sixth and tenth arithmetic checkpoints. The changed
module closure also passed strict Clippy with warnings denied and Rust formatting.

These are **isolated PFT compilation results**, not a successful full Node build.
`isolated_modules.rs` imports the four original PFT modules with normal module
resolution. It links the actual original Cargo-built data-availability crate and
its real SQLite owner. It excludes unrelated Node modules and integration tests;
it contains no replacement owner, parser or arithmetic implementation.

The actual compiler was Rust 1.96.0 (`ac68faa20c58cbccd01ee7208bf3b6e93a7d7f96`),
whereas the repository pins Rust 1.95.0. Both arms retained `opt-level=3`,
`debuginfo=2`, debug assertions and overflow checks. This does not replace the
repository's pinned-toolchain or complete-workspace CI qualification.

The original failures remain in the raw archive:

1. The first full Node build encountered absent original fixture files in the
   sparse working copy. They were restored byte-for-byte using their Git blobs.
2. The next full Node library-test build was terminated by rustc signal 9,
   producing Cargo exit 101 before tests ran. This record does not assert an
   independently established cause for the signal.
3. The first isolated entrypoint used absolute `#[path]` imports, which changed
   nested-module lookup. It failed compilation. The corrected entrypoint uses
   ordinary module declarations beside the original source files.
4. The optional SQLite build gate initially refused a non-absolute compiler path,
   then an incomplete normal loader path set, then an absent original C witness.
   Supplying the actual absolute compiler and installed library directory allowed
   by the unchanged build contract, and restoring the exact original witness,
   completed the original gate without `UNQUALIFIED` warnings. The build-script
   outputs are retained. No build gate, C flags, permission policy or test was
   relaxed. This is a build qualification, not production host authorization.

## Historical input provenance

The original large archive is referenced rather than copied into this package:

- Repository: `TrillionniumFoundation/hepta-private-ci`, PR #7200.
- Published commit: `605e833a62bfe39a517a05113c2919097e5f44e7`.
- Path: `qualification/hcsn_closure_20261124/pft_online_statistics/historical/historical-evidence-compact.tar.gz`.
- Git blob: `502d7e3a75b979c7396aafecf1624ab0355fb577`.
- Size: 5,588,877 bytes.
- SHA256: `f82a4f8d93ee940dff82c2c06a5c9492348bf6f589ae594d538aa40d42f79b28`.

GitHub's directory readback confirmed the published commit, path, blob and size;
the actual local archive was independently hashed. Local integration HEAD
`b19f3f94...` is not used as a published source reference.

The original Chain `prepare_bundle.py` was used unchanged for each executable.
Each bundle binds its actual binary identity, so their execution/version pins
properly differ. Candidate, feature packet, original shard inputs, source
manifests, review and exact-output reference are byte-identical across arms. The
6330-byte candidate and 160095-byte feature packet retain their old digests:

```text
candidate  001f322da2ac470f83a9e502971b79e47c0dca3baa9211fc4abd10ba10b115ae
features   2b9114a30d26f36ce6b20eea8e9f7ed3bae0b8926920b50325334e1524b1e6d1
prediction 16e2be9cede5e71b63e17a06baa8201a078c9128e5fd0bbdf6f163131750f001
```

These are historical synthetic-source training-cache rows. This experiment does
not execute the original feature program, use independent holdout data, connect
live users, exercise Hepta FinalUse/payment owners, or authorize useful-work credit.

## Reviewing and reproducing the scope

`raw-observations.tar.gz` has 204 members, including an index of the other 203
member hashes. It retains the full failure/success logs, all 46 warmup/measured
children, baseline pilot, exact source states, common inputs and per-executable
bundle identities. It excludes large compiled binaries and the original historical
archive; their identities remain explicit. `OBSERVATION.json` pins this archive.

For a normal checkout, first decode the implementation patch as shown above,
then apply it and the regression patch only in an isolated checkout of the stated baseline. The intended normal
test command remains `cargo test --offline --locked --manifest-path
trillionnium/Cargo.toml -p trnm-pon-node --lib pft_`. The retained local fallback
compiled the four original modules directly using the exact linked artifact paths
and flags recorded in `SOURCE_INPUTS.json`; it must not be relabeled as that normal
command succeeding.

`historical_cost.rs` is a retained derivative of the original historical example
with a fixed 64-call loop and exact-output comparison. `measure_cost.py` verifies
both actual executable identities and the equality of retained input bytes, then
performs the fixed alternating schedule and records unfiltered results. It does
not optimize a cutoff, replace inputs after seeing results, or rerun until a
favorable result appears. The unfavorable complete-process result is the outcome
of this qualification.
