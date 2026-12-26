# Fresh authored Hepta head panel grading

This change imports the exact data-only grading portion (lines 1–601 of
`support/hepta_head_grading.rs` at donor
`413447bd103b08a1ad649fb767cc26a19108b55a`), its unchanged
action contract, and the bounded standalone grading CLI. The original
process-entry/owner modules and original historical retained-label test modules
remain on the unmerged donor branch; no historical label, pin or owner
qualification is imported or substituted.

The current fixtures are deterministic authored Q24 inputs. They independently
frame pair artifacts, panel schedules, exposure commitments and retained synthetic
labels and compute expected actions with integer toward-zero arithmetic. To
regenerate the exact fixture into a new path:

```sh
python3 scripts/generate_hepta_head_grading_fresh_current_fixture.py /fresh/scratch/new-panels.json
```

Compare that file byte-for-byte to
`trillionnium/crates/trnm-pon-node/tests/fixtures/hepta-head-grading-fresh-current-v1/fresh-grade-panels.json`.
Run the separate current regression tests with:

```sh
cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --test hepta_head_grading_fresh_current
```

These 22 controls cover unsigned/signed/unique action grades; lowest-versus-
unique tie behavior; uncertainty abstention; schedule, row and effective-input
identity refusals; exposure, label, profile and separate retained pin refusals.
They exercise opaque label-free prediction before synthetic grading. No live
grader, historical capture, process ownership, durable retirement, independent
source authentication, useful-work qualification or payment is asserted.
