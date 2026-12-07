# Bounded BEP52 request window: native development observation

Base: `fa0f8dc1c16bf3c015e9450561ac1ba72343c8e2`. The six implementation files
in [implementation-source.json](implementation-source.json) retain exactly the
Rust bytes tested below. [The original input manifest](bt-window-source-manifest.json)
binds all 2,460 packaged inputs before the later documentation, current-source
map and generated inventory updates. Its SHA-256 is
`0306cff1565b057439f3b5d622ec12b52b50e6c4b4ff50db18fa1248adc37d2c`.
These observations are development evidence, not a whole-repository CI receipt
or a production/consensus qualification.

## Implemented behavior

The explicit `fetch_cell_bep52_storage_windowed_v2` API accepts a validated
window of 1 through 64 requests. Each request transfers at most 16 KiB.
Only one original manifest chunk, at most 4 MiB, is privately staged.
Requests retain their original fixed deadlines and exact coordinates/lengths;
later requests and controls cannot renew the earliest pending deadline.
Correlated, out-of-order replies fill their distinct pending slots. Unrequested,
duplicate, wrong-index or wrong-length replies refuse the peer. A correlated
reject also refuses this peer in the new explicit API.

The original metadata pins, complete chunk SHA-256 and BEP52 root checks,
verified CAS publication, and ordered complete-payload digest remain mandatory.
Peer retries and continuations use the same caller-owned reservation,
cancellation latch, refused-peer set and cumulative wire counters.
Fully published earlier chunks survive later partial failure. The historical
single-request API and complete-release owner's default call remain unchanged.

The real TCP control requires the peer to receive all eight requests before
sending any reply, then reverses their order. This verifies actual pipelining,
without treating a configuration field as throughput evidence.

## Actual native commands and results

All commands used Rust/Cargo 1.95.0 on the configured AI395 Linux host, with
4 build jobs and a 16 GiB process memory limit. Project preflight passed.
The first five rows retain the same 2,460 source input hashes before and after.

| Command after `cargo +1.95.0` | Actual result | Elapsed command seconds |
| --- | --- | ---: |
| `test --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --lib cell::bep52_storage::peer::tests -- --test-threads=1` | 17 passed, 0 failed, 0 ignored | 34.802 |
| `test --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --lib cell::bep52` | 93 passed, 0 failed, 0 ignored | 9.206 |
| `test --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --all-targets --all-features` | 951 library + 69 other tests = 1,020 passed; 0 failed, 0 ignored | 148.475 |
| `test --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --doc --all-features` | 17 passed, 0 failed, 0 ignored | 1.229 |
| `clippy --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --all-targets --all-features -- -D warnings` | Passed | 17.176 |
| First command, from independently unpacked DA-only source closure | 17 passed, 0 failed, 0 ignored | 29.666 |

All native test commands used `-- --test-threads=1`. Filtered groups overlap the
complete DA run and are not independent counts to add together. Raw stdout/stderr
and machine receipts are retained alongside this file. Command elapsed time
includes any compilation and is not a network-throughput measurement.

Eight added tests cover window limits; native transfers at windows 1/8/32/64;
the eight-request reversed TCP stream; seven adversarial response cases;
verified-cache retention and same-session recovery after partial failure;
the earliest deadline despite later replies and keepalives; cancellation that
cannot be unlatched; and cached per-chunk-valid bytes whose declared complete
payload digest is wrong. Nine retained peer tests run unchanged.

## Scoped source-package check

The separate DA-only archive contains 800 original-byte files and is
1,525,616 bytes as XZ, SHA-256
`b69490e9a60a12635a32f3a053975def16578d031d4cada607f28a9dafcc08af`.
It exceeds a 1.2 MB limit. No upload admission or cloud execution is claimed.
The [package manifest](bt-window-da17-only-manifest.json) records every included
file and the original SHA-256 of the sole omitted crypto-own-unit-test
Wycheproof fixture. Cargo manifests, Cargo.lock and source bytes were not
rewritten to reduce size.

The archive was unpacked into a legitimate sparse Git worktree from the
actual base, with all original workspace manifests and actual target entry
files. The omitted fixture was absent before and after compilation.
The scoped DA dependency build and 17 peer tests passed; this does not validate
crypto's own unit tests or the full sparse repository.
[Setup failures](retained-setup-failures.json), including the initial missing
dependency and unmaterialized sparse index, remain recorded.

## Source maintenance and open work

Only the current-source correspondence and its reviewed roster/pins are rebound.
The frozen PQ V1 corpus and guards, historical campaign records, and every
HOLD/qualification field retain their previous bytes/meaning. The two added
Rust modules are registered by the existing generated source inventory.

Actual WAN throughput, concurrent multi-peer assembly, source disk/hash/CPU
admission, complete-release owner integration and cloud repeat are separate
work. This API alone does not wire the complete-release owner to a pipelined
default or close a PoN/Hepta security obligation.

The [source-maintenance gates](first-review-gates.json) pass the current HOLD
correspondence, generated inventory, 43 real Git/filesystem negative tests,
18 current-map negative tests, 113 frozen-source negative tests and workspace
format checking. These source/metadata controls do not confer native PQ or
whole-chain qualification. Their raw logs are retained alongside the receipt.

[The raw-log index](raw-logs.json) gives each original stream byte length and
SHA-256 plus its lossless gzip identity. Original terminal whitespace and blank
lines are preserved. The earlier whole-diff whitespace refusal is retained in
the review observations; source text is not normalized to hide it.
