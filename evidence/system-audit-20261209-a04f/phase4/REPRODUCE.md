# Reproduce the fixed local strong-content matrix

This is an experimental observer over production reference
`bf8121942397043195a1f82e295786f668668b0b`. It does not modify the existing default
observer or any production library source. Run only in a separate development
worktree. The original runtime receipts use the HeptaRuntime `rog` host; those
paths identify that execution, and may be replaced with an isolated worktree
and cache location for an independent reproduction.

1. Materialize the reference workspace, root project/preflight files, `config`,
   `scripts`, `tests` and `rust-toolchain.toml`. A sparse checkout must also
   materialize an index (`read-tree -mu HEAD` after `--no-checkout`); otherwise a
   clean-status gate correctly refuses. The retained `tests/fuzz` module and
   `config/pon/work-profile-v1.json` are real compile/format inputs.
2. Verify the exact reference commit and unchanged tracked files. Run the
   repository's `bash scripts/project-preflight.sh` before edits or builds.
3. Copy the **formatted** three observer files into the same relative example
   paths under `trillionnium/crates/trnm-data-availability/examples/`:
   `strong_parallel_throughput_observer.rs`,
   `strong_parallel_throughput_observer/fixture.rs`, and
   `strong_parallel_throughput_observer/sources.rs`.
   Use `native-evidence/formatted-observer/` from the native archive or the
   curated `observer/` files, not the retained pre-format inputs.
4. Keep the exact Cargo.lock. Rust/Cargo 1.95.0, no new dependencies. The original
   environment used `CARGO_BUILD_JOBS=2`, `CARGO_NET_OFFLINE=true`, CPUQuota=200%,
   MemoryMax=8 GiB and nice=10. Offline execution requires the already cached
   dependencies; an absent cache is not a passing result.

From the `trillionnium` workspace, the actual validation/build commands are:

```bash
cargo +1.95.0 fmt --all --check
cargo +1.95.0 clippy --locked --offline -p trnm-data-availability --example strong_parallel_throughput_observer -- -D warnings
cargo +1.95.0 build --locked --offline --release -p trnm-data-availability --example strong_parallel_throughput_observer
cargo +1.95.0 metadata --locked --offline --format-version 1
```

Invoke the built release executable with its required explicit argument:

```bash
target/release/examples/strong_parallel_throughput_observer --strong-content-matched-v1
```

When `CARGO_TARGET_DIR` is set, use that directory instead of `target`. Preserve
stdout/stderr and an actual terminal receipt separately. The executable itself
prints the preregistration before any transfer, then the fixed twelve rows and
two source-final records. It refuses unspecified profiles and exits nonzero
when any row or final owner check fails. Do not repeat a failed row under a fresh
source owner or discard it. An independently repeated full campaign is a new
observation with its own source/executable identities.

The extra experiment has an original 500-second internal absolute deadline,
5-second request timeout and fixed persistent owner caps; an outer supervisor
may kill it at 600 seconds. This deadline is a maximum, not a required runtime.
The actual successful matrix lasted 12.184 seconds.

Read the complete raw log with:

```bash
python3 analyze_strong_matched.py 17-strong-matched.stdout.jsonl strong_matched_analysis.json
```

The strict reader requires all fifteen records, exact fixed tuples, source
continuity, unchanged strong pins, actual suppliers and full wire equality. Six
distinct corrupted-log controls must be refused. Its validation is limited to
this controlled experiment's reports and does not establish independent remote
measurement authenticity.

`plot_strong_matched.py` renders the stored observations with Matplotlib. The
figure shows all individual measurements and medians, not confidence intervals.
Report both `complete_transfer` and `fully_validated` scopes exactly as described
in `READBACK_ZH.md`. The old and new APIs both include native ordered full-payload
verification; the latter timing additionally includes the observer's independent
SHA-256 destination scan. No WAN, p99, complete-model or isolated-SHA512 claim is
permitted by this dataset.
