# Reproduce the checked-byte optimisation evidence

This directory is paired with the sibling `phase4/` evidence directory. The
reviewed implementation base is exactly
`bf8121942397043195a1f82e295786f668668b0b`, plus
`checked_storage_bytes.patch` whose SHA-256 is
`f3e4ac78754f363793d845106d9d56eb3231f970b80a79ed173935bdc21c6dad`.
No V3 complete-owner patch was present in this campaign.

## Offline readback

Run these commands from this directory:

```sh
python3 compare_phase4b.py
python3 plot_optimization.py
```

The comparator imports the unchanged strict phase4 reader, validates both full
15-record logs, compares fixed profile/content/observer fields, and checks
unchanged source read/hash credits for every matching tuple. Its six negative
reader controls reject duplicate observations, changed wire counts, reset owner
counters, missing payload verification, changed expected pins and discontinuous
source finals. The comparison writes the two JSON summaries in this directory.
The plot consumes all 24 validated observations, with no excluded row; it needs
Matplotlib. A first plot-only schema error is preserved in
`plot_optimization-attempt01.py` and `plot-attempt01.stderr`.

`phase4b-native-evidence.tar.gz` must hash to
`7d2ec5b47dcddebe81f1a01ea0d2da9fb4d94375b6c9f408d973a9ab2087de1e`.
It contains 96 regular files. After a safe extraction, recompute every entry in
`29-archive-manifest.json` (95 paths, exact size and SHA-256). The manifest itself
is covered by the archive digest. `archive-local-verification.json` records the
completed download/readback check, which proves internal artifact consistency,
not independent remote execution attestation.

## Source and regression recreation

Use a new isolated checkout of the exact base commit. Do not apply the patch to
the shared integration checkout or reuse an active worktree. Materialize the
repository's required config, scripts, tests, formal and evidence inputs; a full
checkout avoids sparse include-path omissions. Run the repository preflight:

```sh
bash scripts/project-preflight.sh
git apply --check /absolute/path/to/phase4b/checked_storage_bytes.patch
git apply /absolute/path/to/phase4b/checked_storage_bytes.patch
```

Copy the exact three independent observer sources from sibling phase4's
`observer/` directory into `trillionnium/crates/trnm-data-availability/examples/`
with their directory structure intact. These sources are identical before and
after optimisation. They are additional experiment sources, not modifications
to the existing default observer. In the scratch working copy, the same files
also exist in `phase4/native-evidence/formatted-observer/`.

Use Rust 1.95.0 and the unchanged Cargo.lock
`a502db1b61b7318ed9619890be2acae2b53aedd4539a7e9770d9849bb5921d4e`.
From `trillionnium/`, run with `CARGO_BUILD_JOBS=2` and a dedicated or otherwise
idle target directory:

```sh
cargo +1.95.0 test --locked --offline -p trnm-data-availability --lib checked_storage -- --nocapture --test-threads=1
cargo +1.95.0 test --locked --offline -p trnm-data-availability --lib cell::version_content::tests::public_chunk_checker_retains_independent_legacy_hash_and_error_order -- --exact --nocapture --test-threads=1
cargo +1.95.0 test --locked --offline -p trnm-data-availability --lib cell::bep52_storage::peer::tests::strong_content:: -- --nocapture --test-threads=1
cargo +1.95.0 test --locked --offline -p trnm-data-availability --all-targets -- --test-threads=1
cargo +1.95.0 test --locked --offline -p trnm-data-availability --doc
cargo +1.95.0 clippy --locked --offline -p trnm-data-availability --all-targets -- -D warnings
cargo +1.95.0 fmt --all --check
cargo +1.95.0 metadata --locked --offline --format-version 1
cargo +1.95.0 build --locked --offline --release -p trnm-data-availability --example strong_parallel_throughput_observer
```

Expected targeted counts are 3, 1 and 14; these overlap and represent 16 unique
tests, including four new tests. Full all-targets counts are 1,009 library plus
69 other tests = 1,078, with no ignored tests. Docs: 17. Graph: 26 workspace
members and 183 resolved nodes. Do not sum targeted counts into the full count.
The exact six resulting source hashes appear in `source-final.json`; every
other one of the 1,790 inspected production workspace files must still match
the base, and the observer files must match phase4.

## Matching performance conditions

The original native host used ROG x86_64, Rust 1.95.0, a systemd cgroup with
`cpu.max = 200000 100000`, `memory.max = 8589934592`, nice 10, and no other team
benchmark. CPU affinity was 0–31, so the 200% limit is a quota rather than pinning
to two cores. The exact command was the release executable followed by:

```sh
--strong-content-matched-v1
```

The executable hash was
`6622a641a32980641fee0349c8fa9b72a3d90e507b4d3df78ffadbb99b455dda`.
Compiler/environment differences can change ELF bytes; those would constitute
a different build identity and must be recorded. The executed ELF hash and all
sources were rechecked after the single matrix.

Keep the original 12-row order, 32 MiB payload, W64, one/two peers, three repeats,
10 ms one-way proxy, 16 KiB segments, queue 64, 500 s original deadline, 5 s
request timeout, persistent source owner CPU 10 s and connections [12, 6]. Do not
recreate owners between rows or alter source read/hash/message budgets. This is
a separate campaign from phase4, not a retry or extension of an exhausted owner.
Start a new destination per row; source cache state is warm/unspecified. Do not
label these measurements WAN or whole-model throughput.

The original process-level wrapper timeout was 550 s within a 600 s runtime job.
It produced exactly one registration, 12 observations, and two source finals.
Any timeout, rejected row or partial log must remain in the denominator and
archive. Do not rerun simply to replace an unfavorable row. The independent
destination verification is outside `complete_transfer` and inside
`fully_validated`, as in the unchanged observer.

## Exact orchestration and receipts

The following scripts are archived as exact records, not restart instructions
for their existing completed paths/identities:

- `prepare_and_targeted_remote.py`: isolated worktree, patch, formatting,
  source snapshots and targeted controls.
- `regression_remote.py`: full retained/doc/Clippy/fmt/locked-graph/release gates.
- `performance_remote.py`: execution plan, exact profile and one matrix.
- `package_native_evidence_remote.py`: complete evidence packaging, excluding
  only the reproducible baseline ELF while retaining its hash/path.

`native-terminal-receipts.json`, `archive-terminal.json`, and the native archive
contain authoritative completion statuses, command argv, every stdout/stderr
and output hashes. The build identity records `performance_executed: false`
because it was written before execution; the later execution receipt records
the actual successful run. The retained intermediate review-state labels do
not supersede the final terminal/execution receipt.

The native runner does not establish PoN security, release activation,
independent data availability, anti-quantum qualification or production SLA.
