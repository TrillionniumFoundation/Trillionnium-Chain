# Storage adversarial audit and bounded native evidence

This delivery preserves two demonstrated defects and their native fail-to-pass
controls: admitted suppliers lost on connection-budget exhaustion, and a ready
supplier missing its original deadline because another handshake blocks setup.
The existing parallel API now interleaves Unix setup and data. Native execution
was observed on Linux x86_64 only. See [AUDIT.md](AUDIT.md) for findings, source
locations, system limitations and primary research.

## Identities and qualification

The baseline is `dc4bbc311e9aaba73cd3b94fdc100d7fa9de3236`.
Main `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` is a separate snapshot;
the later `a1ec973d8be0927f2ad3ee877074f67cc8e27770` retains a real libtorrent
2.0.13 bidirectional observation, credited separately. No commit or push is
performed by this delivery.

All new native Rust gates and throughput rows here use Rust 1.95.0 and the
original lock SHA-256
`a502db1b61b7318ed9619890be2acae2b53aedd4539a7e9770d9849bb5921d4e`.
The final integration's dependency change and complete workspace gates are
separate evidence. Retained source snapshots are small exact changed-source
sets plus generator/manifest/lock files; they contain no model payloads,
downloaded dependencies, native binaries or full repository archive.

No network, production activation, full-model loading or distributed-learning
qualification is inferred. All throughput results retain `HOLD_NO_GO`.

## Files

| Directory or file | Meaning |
| --- | --- |
| `budget-and-first-v1/` | Original setup failures, true budget red/green, old 113/4 failure, serial control, first matched-v1 raw rows and exact source set. |
| `corrected-v1/` | Separate full v1 run after comparison metadata became conditional; source and terminal receipts are retained. |
| `hol-v2/` | True original-deadline HOL red/green, negative controls, complete DA gates, v2 raw rows, source/identity/lock and runtime receipts. |
| `analyses/` | Independently checked campaign summaries, falsified-evidence controls and finite conditional placement bounds. |
| `quota-review/` | Security agent's independent 2-by-2 TMPDIR/thread controls, actual EDQUOT strace and original-binary default-worker 117 PASS. |
| `patches/` | Frozen production/test and observer patches, plus explicitly historical stages. |
| `scripts/` | Offline independent analysis and replay, finite bounds computation, and original/fixed v2 measurement wrappers. |
| `interop-prepared/` | Frozen a1ec runner/source and already existing private libtorrent/Python identities; no new interop execution yet. |
| `MANIFEST.json` | Every delivered file's byte length and SHA-256, excluding this self-referential manifest. |

The native wrappers name original remote task directories for forensic
reproducibility. They are not general installers and should not be blindly
launched against someone else's paths. The offline verifier below makes no
native call and starts no peer service.

## Offline replay

From this directory, with Python 3 and its standard library:

```bash
python3 scripts/verify_delivery.py
```

This checks all retained file bytes, then independently analyzes all three
separate qualified 36-row campaigns. It verifies source hashes against each
campaign's own frozen source set, rather than using current mutable source.
It also reruns 11 falsified-evidence controls: missing tuple, larger cap,
counter refunds, wrong arithmetic/root/owner, deadline extension, missing
readback, failed native receipt and outer-hash mismatch. It writes only
temporary analysis outputs and compares their substantive results with the
retained summaries. Its PASS is an offline consistency result, not a rerun
of the native experiments or independent attestation of self-reported counters.

## Native results and failures retained

- Budget regression: native red `BEP52 connection budget`, then green with
  one original connection allowance, no second dial and no retry refund.
- HOL regression: native red `BEP52 original deadline`, then green under the
  same 300 ms total/request deadline. Slow-first and slow-second controls,
  bad metadata, cancellation, partial-frame and connection-error controls
  remain in the candidate. The full window suite passed 26 tests.
- Original-lock DA gate: 1,051 tests across all targets/features, 17 separate
  doctests, strict Clippy, workspace format and 26-package metadata passed.
  This is not a claim that all 26 packages' tests ran in this DA gate.
- The first focused run's 113 PASS / 4 FAIL remains intact. Independent
  controls observed `/tmp` user-quota EDQUOT and passed the same original
  binary's 117 tests with default workers in an owned home TMPDIR.
- Failed dependency/fixture setup attempts and the first new-test compile
  error are preserved, and are not mislabeled as native protocol red tests.
- HOL v2 attempt 01 completed its captured observer output but its outer
  wrapper failed while constructing a receipt. Its raw rows, Python exception,
  failed runtime status and exact wrapper are retained. No native exit code is
  reconstructed after the fact. These rows are excluded from qualified results.
- HOL v2 attempt 02 is a new full 36-tuple run, using fresh original owners;
  it does not resume attempt 01. Actual native and runtime exits are 0.

## Matched throughput scope

The original repository's 48 rows are not changed or merged with these
campaigns. Each new matrix has 8/32 MiB payloads, three modes, source-work
accounting off/on and three repeats. The third mode adds a second complete
replica. Both sources, the client and bounded 20 ms-delay proxy run on one
physical host. There is no configured bandwidth cap/loss, no WAN or independent
provider test, and no physical-I/O/peak-RSS measurement. Source pages are
warm/unspecified; each destination SQLite is fresh.

For final HOL v2, 32 MiB verified MiB/s medians are 26.030/25.111/41.792 with
source metering off, and 25.688/25.594/42.254 with it on, ordered as blocking
W64 / nonblocking one peer W64 / nonblocking two peers W64. Full statistics
and CPU observations are in `analyses/hol-v2.json`. Three repetitions do not
provide a statistical tail guarantee or an across-campaign causal estimate.

## Current interoperability boundary

The a1ec observer's native fetch calls the actual parallel API at one peer
and W64. Its retained 2.0.13 results cover a complete 8,388,860-byte member
in both directions and wrong-torrent refusal; they do not cover a complete
release, two-peer setup HOL, DHT or WAN operation. The new integrated rerun
will use the unchanged frozen runner and original 260 s suite / 90 s native
operation / 5 s request deadlines. Its private tools are ready on ai395,
but the exact final integrated ELF is pending. The tools-prepared state
is not a successful interop result.
