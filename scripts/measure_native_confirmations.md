# Local native confirmation group cost

This optional Linux experiment compares the existing native confirmation APIs on synthetic development ledgers. It changes no workspace dependency, network service, service budget, protocol rule, persistent schema, or production authority. It records local read costs only. It cannot establish public throughput, finality or independent network freshness.

## Reproduce

Use the native tree from [0dc71a7e](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/0dc71a7e7e002ea50e99f2ee182e13249bf73f80/trillionnium), Git tree `30663bb31803fd1fe41c4e4a07c8b8626c3c54cd`. The runner checks this tree and the working copy diff, Cargo.lock and the native test fixture. It also checks the compiler version, one default-feature rlib and a native SQLite layout record in the specified Cargo target. These checks do not attest an arbitrary previously built target. Use a fresh dedicated target with the exact source and offline locked dependencies. The report includes hashes of the directly linked libraries. The current commit can include the scripts if the pinned native tree is unchanged.

Run from the project root on Linux x86-64 with Python 3.11 or newer and Rust 1.95.0. Use an absolute path to the toolchain's rustc. The command below uses the build profile for existing native integration tests. The cargo command prepares the libraries and does not run the integration tests. Keep `report.json` outside the source tree.

```bash
set -eu
bash scripts/project-preflight.sh
export RUSTC="$(rustup which --toolchain 1.95.0 rustc)"
export PATH="$(dirname "$RUSTC"):$PATH"
export CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_INCREMENTAL=0
export CARGO_TARGET_DIR="$(mktemp -d)"
cargo test --frozen --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --test native_node --no-run
python3 -B scripts/measure_native_confirmations.py --rustc "$RUSTC" \
  --debug "$CARGO_TARGET_DIR/debug" > "$CARGO_TARGET_DIR/report.json"
python3 -B scripts/measure_native_confirmations.py --check "$CARGO_TARGET_DIR/report.json"
```

With a standalone toolchain, set RUSTC directly instead of resolving it through rustup. For an external copy of these two scripts pass `--chain /path/to/Trillionnium-Chain`. The verification command requires only the two scripts, Python and the local report. Verification checks result consistency. It cannot establish the authenticity of a supplied file or independently re-execute the original checks.

## Experiment

- Each process builds a new temporary ledger using [the repository's signed transfer helper](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/0dc71a7e7e002ea50e99f2ee182e13249bf73f80/trillionnium/crates/trnm-pon-node/tests/native_node.rs#L748-L835). The Python driver copies only this helper from the pinned source into its build directory. Only public, valueless development accounts are used. Four transfers enter at each of heights 1, 64 and 129. Every packet is generated, admitted and activated through normal native calls. The development observation time is fixed at 1800010000 as in the native tests.
- The [64-link recursive SQL batch](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/0dc71a7e7e002ea50e99f2ee182e13249bf73f80/trillionnium/crates/trnm-pon-node/src/store.rs#L3800-L3879) is crossed at 65 and 129. Measurements use heights 64, 65, 128, 129, 129 after closing and reopening the owner within the process, and 135. No finality or execution authority follows from the observed depth or chain work.
- Three serial process orders rotate the single, body and all modes. One process always uses one measured mode. Its fixtures, verification reads and storage are isolated from the other modes. The requests are already available in inclusion order and share a common view, timestamp, cancellation and all-or-nothing outcome. Single uses one [native call with progress](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/0dc71a7e7e002ea50e99f2ee182e13249bf73f80/trillionnium/crates/trnm-pon-node/src/store.rs#L6914-L7053) per request, body uses one per consecutive four, and all uses one for the complete set. The caller does not wait for additional requests, cache results or remove query pairs.
- In each view the measured first read precedes ordinary single confirmation calls that check all fields, followed by three measured repeats. The first read is the first group measurement in that view. There is no OS cache reset. The first and all repeated answers must match the single-call reference exactly. The verifier checks stable identities and every field across processes. An in-process discrepancy fails the run. These calls share native code and cannot independently prove the correctness of that code.
- The same-group contract does not apply to independent cancellation domains, per-item deadlines, differing clocks, different owners, partial results or queries that must individually re-observe concurrent updates. The native API rechecks the local generation and epoch, validates each membership, and visits the full active chain for each group. The experiment does not modify those checks.

## Read the report

One timing window covers returning all observations in order. Clock and memory samples and result serialization lie outside its elapsed time. `setup_ns` includes generation and admission since the previous view or the owner close and reopen. `view_ns` includes measurement, reference calls and result comparisons. `subprocess_ns` includes process start, setup, readback, cleanup and result output. Compilation is separate.

`header_trace_bytes` counts bytes returned to Rust, excluding SQLite page reads. `bodies` counts distinct included blocks per group summed over all calls. `run_queue_ns` is the current thread's runnable delay delta in Linux schedstat. It does not measure blocked I/O. Thread and process CPU intervals bracket the wall timer. The intervals overlap and should not be added together. There is no public remote-history budget wait on this local API. The script does not infer a cause for unexplained wall time.

`max_sampled_hwm_kib` is the largest Linux VmHWM sample observed for the entire process, including fixture setup and reference reads. Per-window samples and counts of decreases remain available. These samples can fluctuate and do not isolate query allocations. The three repeated reads per view share caches and are not independent machines. No pass criterion depends on a speedup.
