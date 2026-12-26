# Repeated M06 full-block observations

[Observation](observation.json) used the M06 code and locked dependencies from
`660e56ddb933c9a30740599d86ea932d07dc6f5e` with Cargo and Rust 1.95.0,
release profile on a shared Linux x86-64 host, without the optional OpenSSL
feature. The same binary ran five times. In each process the repository's
ignored observation retained all 84 rows, including 12 warmups, and checked
every signature count, parent, receipt, ledger and state commitment against
the one-worker result. Each timed arm uses 4 workers and 256 transactions.

| Distinct senders | Candidate faster pairs | Reference median ms | Candidate median ms | Median paired ratio |
| ---: | ---: | ---: | ---: | ---: |
| 2 | 29/60 | 19.958 | 18.142 | 1.0095 |
| 64 | 32/60 | 29.522 | 28.222 | 0.9765 |
| 256 | 32/60 | 46.486 | 42.581 | 0.9820 |

Pairs are ordered by process and original pair identifier within each cohort.
A ratio below one means the candidate took less wall time in that pair.
The paired median is different from dividing two marginal medians. The two
statistics even disagree on direction for two senders. All three cohorts
have process medians on both sides of one. Fewer repeated state operations
do not guarantee lower wall time. These repeated fixtures on a busy machine
give no independent-trial, capacity, CPU or network estimate.

## Reproduce on Linux

Use a fresh output directory outside the checkout. Inspect Cargo's build
output for the absolute test binary path, then supply that path as BINARY.

```sh
bash scripts/project-preflight.sh --audit
cargo test --manifest-path trillionnium/Cargo.toml --release --locked --lib -p trnm-mvcc-fee --no-run
python3 tests/experiments/m06_paired/paired_m06.py "$OUTPUT" --run "$BINARY"
python3 tests/experiments/m06_paired/paired_m06.py "$OUTPUT" --replay
```

The original Recorder preserves the complete stdout, stderr, wait4 receipt and
binary endpoint binding for each repetition. Keep the directory private because
the receipts contain local filesystem names. This published summary contains
the binary and stdout digests for comparison. It cannot authenticate a build
or replace the underlying records. Replaying runs checks internal consistency
only. New measurements will have different timings and stdout digests.
