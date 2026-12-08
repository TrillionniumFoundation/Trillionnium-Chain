# Cell storage and BEP52 adversarial audit

## Snapshot and attribution

Audited main `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` and storage candidate
`dc4bbc311e9aaba73cd3b94fdc100d7fa9de3236`. The continuation is isolated in
`fix/chain-bep52-budget-20261208-06bb`. `source_identity.json` binds selected
source SHA-256 and Git blobs. Other-session untracked changes in the reference
checkout were not changed or treated as this audit's work.

The later interoperability candidate is
`a1ec973d8be0927f2ad3ee877074f67cc8e27770`. Its retained interop observation is
credited below. The new budget/HOL tests and measurements use dc4bbc31 plus
the exact source manifests and patches in this delivery, not an invented
commit. Final integration and updated dependencies are separately gated by
the parent audit. The tested Cargo.lock SHA-256 is
`a502db1b61b7318ed9619890be2acae2b53aedd4539a7e9770d9849bb5921d4e`.

Paths abbreviated as `cell/...` below start at
`trillionnium/crates/trnm-data-availability/src/`. Findings about the original
candidate use its original line numbers. New implementation line numbers
refer to `hol-v2/hol-final-source-snapshot`, whose manifest SHA-256 is
`0894148590f401dc33401003396b9e0a1672fe0ae2604a02e3dd891c3c996eca`.

## Findings

### S-01: connection-budget exhaustion discards a usable admitted peer

Status: native red/green demonstrated and minimal fix prepared. Affected candidate:
`dc4bbc31`, not main (the parallel API is absent from main).
`trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/parallel.rs`
lines 149–179 calls `session.connection()?` for every candidate before starting
data work. If one allowance remains and two endpoints are supplied, the first
healthy admitted complete supplier is dropped when admission of the second
endpoint fails. No data request has been sent. The serial path can finish from
the first supplier without considering another endpoint.

The new real-TCP regression uses a complete supplier, a second uncontacted
listener and `max_connections=1`. It requires verified completion from the
first, no second connection, and refusal of a subsequent cold-cache retry under
the same exhausted owner with unchanged counters. It does not increase quotas,
refresh deadlines or weaken verification.

Rust 1.95.0 with the original locked dependency graph reproduced the defect:
one test failed specifically with `Invalid("BEP52 connection budget")`. The
same test passed after the private allowance predicate and guarded admission
break were added. Raw red SHA-256:
`5fb94f746e5c075c5bbaed4315736f44fcf728542a68c74c32e0aae6fbda2901`;
raw green:
`041098c4314081e2dffb26eaaea3027d0432adad05221bec708ff68ce6d4e873`.
The fix stops optional new admission only when a usable peer already exists;
a completely exhausted owner with no admitted peer still fails. No consumed
UDP/TCP attempt is refunded. The regression verifies no second dial and an
unchanged-counter cold-cache retry refusal.

### S-02: serial setup exhausts an honest supplier's original deadline

Status: native red/green demonstrated; fixed in the existing parallel API's
Unix implementation and locally tested on Linux x86_64. The original
candidate's same file, lines 149–184, serializes connection, metadata and
initial unchoke admission before data work. A withholding endpoint consumes
a timeout while an already metadata-verified healthy supplier is idle.
This is a liveness failure under the original deadline, not merely a slow
benchmark. Existing partial-body controls exercised only the later data
phase and did not close this setup-phase gap.

A bounded real-TCP observation now confirms this cost. A slow second endpoint
received the handshake at 3.377 ms but withheld its reply. The good first
endpoint saw its first data request only at 204.589 ms, after the original
200 ms request timeout; verified completion was 207.986 ms under the original
2 s deadline. These are one native diagnostic observation, not a latency
distribution. Raw log SHA-256:
`a8a49e977982cd0858865ace696b56ed662e51db5833b3913f86274f47c2d43a`.
The diagnostic keeps the unmodified deadline and does not require the delay
to remain in future implementations. A separate actual fail-to-pass test
then set both original total and request deadlines to 300 ms, with an honest
first supplier and a withholding second handshake. The old implementation
failed with `Invalid("BEP52 original deadline")`; the new implementation
completed the exact ordered payload in the same deadline. Its raw red/green
log hashes are respectively
`b167b6912defcca3085994632a61adbe949ef5bcb0a98abab32a8f3e7c3a67fc`
and `b064c289eb5237277e520a391d749de832a095edc6e2520e0cf6d4ed07371ed2`.

The private `cell/bep52_storage/peer/parallel/setup.rs` uses nonblocking
connect/handshake/extension/metadata states, advancing pending peers between
data steps. Lines 89–119 check poll readiness, SO_ERROR and the actual peer
endpoint. Safe `OwnedFd` conversion supplies the existing `TcpStream`;
no detached worker, new public API, owner clone, counter refund, peer-limit
increase or global-deadline extension was added. Full metadata verification
is shared with the old synchronous path (`peer.rs` lines 353–377).
Successful handoff reuses socket, incoming-frame state and peer state.
Partial frames and keepalives do not refresh the phase timer. The public
limit remains eight peers and all traffic uses one mutable owner.

The added controls test a withholding first peer plus a ready second peer;
eight identity/extension/metadata/correlation faults before chunk publication;
partial metadata plus keepalives under the original 80 ms metadata timer;
a 17-byte send allowance that stops a partial handshake without refund;
cancellation that stays latched after its flag is cleared; and a refused
socket that must not pass as connected. The partial-write control is a
real capped socket write, not a claim that OS short writes were forced or
performance-qualified. The complete 26-test window suite passed.

Only Linux x86_64 execution was observed. `cfg(unix)` does not by itself
qualify every Unix platform. The non-Unix path retains serial setup and
has not obtained this HOL result. Root integration changes the first
comment from “authenticated” to “metadata-verified”; no public-key peer
authentication was implemented, and the original tested source is retained.

### S-03: discovery client does not establish a decentralized storage network

Main and storage share the exact `cell/bep52_peer/dht/lookup.rs` blob. Lines
1–12 and 117–130 define a bounded IPv4 BEP5 client: no persistent routing,
announce or automatic TCP dialing; eight queries and 32 returned peer hints.
UDP/TCP share the original attempt owner. The caller supplies transaction IDs
and approved bootstraps. ID/endpoint correlation is not authentication,
independent custody or Sybil/eclipse resistance. Location hints establish
neither availability of bytes nor authorization to load them.

### S-04: complete-release capacity and composition remain bounded

`cell/bep52_peer/release.rs` lines 12–17, 62–66 caps a complete release at 16 GiB
and 4,096 chunk references. TCM1's separate 64 GiB object cap is not a qualified
complete-model capacity. `cell/release_snapshot.rs` lines 1–8 and 83–115 binds
one model/environment/tensor/composition snapshot; dense F32/F16/BF16 is
supported, but quantized formats, unknown codecs and dynamic-loader fallbacks
are absent. An owner inventory cannot discover omitted dependencies. A union
of cells from incompatible generations is not an executable model.

Increasing a size constant cannot qualify large models. Quantized semantics,
complete memory/storage admission, actual loader execution and fault recovery
need separate implementation and evidence.

### S-05: throughput observations require matched I/O controls and explicit scope

Tracked `evidence/bep52-parallel-data-20261207-7dca/README.md` records 48
completed synthetic rows over same-host TCP with configured 20 ms propagation
RTT and three repeats per mode/accounting arm. Its 32 MiB, source-budget-off
median verified goodputs are 0.754 MiB/s (legacy W1), 28.620 (W64) and 41.663
(two-peer W64). These are retained repository observations, not this audit's
rerun measurements. Each supplier prepares/verifies the complete member before
serving a subset, so two suppliers are two full replicas, not partial-member
seeds or RS-share availability. W64 is blocking while two-peer W64 is
nonblocking; the comparison cannot isolate peer-count causality. There is no
one-peer nonblocking arm in that original matrix. This audit adds that arm
and keeps the original 48 rows intact. WAN loss/congestion, independent
domains, physical I/O and peak RSS remain unmeasured. The 32 MiB staging cap
is not a process RSS cap.

The independently checked final HOL v2 matrix contains all 36 frozen tuples:
8/32 MiB, blocking W64 / nonblocking one-peer W64 / nonblocking two-peer W64,
source-work accounting off/on, and three repeats. Both sizes retain 500 s
original deadlines, 5 s request limits, 9/3 source connections per arm and
10 s thread CPU per source owner. Operations 228–231 and schema
`trnm-bep52-matched-io-throughput-owned-v2` distinguish this campaign from
the two earlier v1 campaigns. Each destination starts cold at the SQLite
level; source OS page-cache state is warm/unspecified. Both two-peer suppliers
are complete replicas. Timing includes source preparation, verification,
cache writes, complete ordered readback and source/proxy completion.

| Payload | Source work | Blocking W64 | Nonblocking 1 peer W64 | Nonblocking 2 peers W64 |
| --- | --- | ---: | ---: | ---: |
| 8 MiB | Off | 23.260 | 22.626 | 34.921 |
| 8 MiB | On | 22.827 | 23.261 | 33.561 |
| 32 MiB | Off | 26.030 | 25.111 | 41.792 |
| 32 MiB | On | 25.688 | 25.594 | 42.254 |

Values are median verified MiB/s across three local observations per cell.
This isolates peer count within the same nonblocking implementation better
than the old comparison; it does not isolate physical machines, bandwidth,
independent operators or disk reads. For 32 MiB, the source-thread CPU
medians rise from 138.4 to 185.7 ms without source-work metering and from
139.2 to 186.4 ms with it when a second replica is used. More suppliers
therefore have a real preparation/verification cost in this implementation.
These descriptive measurements do not establish a latency tail, a causal
comparison across v1/v2 campaigns, full-model loading throughput or training TPS.

### S-05b: third-party interoperability exists within a narrow retained scope

Candidate `a1ec973d8be0927f2ad3ee877074f67cc8e27770` retains a real
libtorrent 2.0.13 observation in
`evidence/bep52-libtorrent-interop-20261207-7dca/README.md`: one complete
8,388,860-byte synthetic tensor member transferred in both directions, plus a
wrong-torrent rejection with no cached chunks. These are retained repository
observations, not new reruns by this audit. Original 16 Rust implementation
source identities match the dc4bbc31 baseline. The separate 2.0.12 native-source
attempt failed because its request crossed the 252-byte tail; that failure is
retained. DHT/LSD/PEX/NAT/uTP were disabled; endpoints share one host and
administrator. It demonstrates neither an entire release nor partial-Cell
seeding, public swarm discovery, independent custody or WAN performance.

The retained native fetch observer actually invokes
`fetch_cell_bep52_storage_parallel_v1` with one peer and W64; it is not only
a legacy serial-client check. It still cannot exercise two-peer setup HOL.
The original 2.0.13 CPython/module bytes and runner were independently read
and frozen for a new run in a task-owned ai395 directory. Their identities
were rechecked and importing libtorrent returned version 2.0.13.0. No peer
sessions have been started for that rerun yet: it awaits the final integrated
ELF including the dependency update. The old candidate result is not claimed
as a current-HOL or updated-dependency qualification.

### S-06: RS(6,4) tolerates missing indices subject to placement

The capacity document correctly distinguishes index losses from domain losses.
With six nonreplicated indices across three domains, counts a+b+c=6 imply a
worst remaining domain of at most two indices, below the decoding threshold
four. `recompute_bounds.py` independently enumerates all 729 labeled placements:
none survive every two-domain loss. This verifies a conditional finite bound,
not physical independence or actual remote storage. Balanced 2/2/2 survives one
domain loss. Any-two-domain tolerance needs at least four distinct indices in
each domain (12 physical placements, roughly 3x payload), or three whole
replicas, plus authentic custody and funded repair.

### S-07: outer SHA-512/PQ signatures do not upgrade inner hashes

`cell/release_snapshot.rs` lines 129–132 explicitly preserves SHA-256 inner
commitments. `cell/pq.rs` has ML-DSA-65 release authorization under a finite
host-pinned key roster and generation/lifetime/revocation checks, while
permissionless on-chain rotation remains separate. BEP5's 20-byte locator is
only a location hint; exact full infohash and independent manifest verification
must stay mandatory. No storage test establishes whole-system quantum security.

The repository also implements stronger byte commitments; they must be credited
separately. `cell/version_content.rs` defines TCV2 payload and per-chunk SHA-512
readbacks, while `cell/content_v2.rs` defines TCM2 domain-separated CCH1 complete
payload commitments and TCC2 full readbacks for all five named dependencies.
`fetch_cell_bep52_with_content` adds the independently pinned strong-content
checks to the older V1 fetch path. These implementations are more than an
outer digest. The storage-piece V2 parallel API audited here still verifies
TCM1/SHA-256 and BEP52; it does not itself accept a TCV2 strong-content view.
Which authority selects the expected root, which complete content path is
actually invoked, and the lowest-security remaining digest/signature used by
that path determine the system-level claim.

## Retain and improve

Retain exact TCM1 payload/chunk identities, full final readbacks, the correct
distinction between 16 KiB BEP52 leaves and larger storage pieces, independently
pinned complete TCV1/CTS1 closures, typed schemas, irreversible resource owners,
failure charging, immutable cache publication and explicit retention/funding
authorities. These are concrete reusable components with negative controls.

Use the chain for small authenticated model roots, adoption decisions, storage
liabilities and settlement. Keep weight/shard bytes off-chain. A version root
must bind tensors, tokenizer, router, composition, ABI and environment; P2P
locates content but does not choose authorized versions. Verify bytes before
cache publication; authorize loading and durable activation separately.

Prefer stable SSD/RAM/GPU residency and coarse prefetch. Missing bytes S over
effective bandwidth B have transfer floor S/B before compute/overhead. A
request window W over 16 KiB blocks has conditional throughput ceiling
W*16 KiB/RTT per peer; at the observer's 20 ms, W=1/8/64 gives
0.78125/6.25/50 MiB/s. These arithmetic bounds are not WAN measurements.

Remaining service work: expiring provider announcements; multiple independent
bootstrap routes; persistent routing; budgets retained through reconnect and
restart; partial-member seeding; authenticated fresh remote reads; genuine
failure-domain placement; paid repair/renewal; and original-window honest
service under withholding. Hashes provide integrity, not long-term custody.

The immediate implementation direction is to preserve the current immutable
version closure and fail-closed verification, then connect a bounded locator
service to independently measured custody and repair. Every load must select
one authorized complete closure before fetching individual cells. A cache
hit or a valid torrent root cannot authorize mixing model generations. A
complete model can be distributed across holders of different complete
Cells; this does not require every peer to hold the whole model. It does
require all dependencies to be simultaneously discoverable and retrievable
under one complete-release budget. Partial-cell sources and erasure-coded
availability are separate features still needing implementation and evidence.

## Primary sources read

- BEP52: https://www.bittorrent.org/beps/bep_0052.html — exact infohash,
  16 KiB SHA-256 leaves, larger logical pieces, piece layers.
- BEP5: https://www.bittorrent.org/beps/bep_0005.html — routing and location
  discovery, distinct from data custody.
- BEP42: https://www.bittorrent.org/beps/bep_0042.html — target-infohash eclipse
  attack and IP-bound ID mitigation, not independent-provider assurance.
- Filecoin: https://spec.filecoin.io/algorithms/pos/ — timely random storage
  challenges and their communication cost; not a PQ guarantee to copy blindly.
- Borzunov et al., NeurIPS 2023:
  https://papers.nips.cc/paper/2023/hash/28bf1419b9a1f908c15f6195f58cb865-Abstract-Conference.html
  — Petals combines partitioned compute, residency, fault tolerance and load
  balancing; its performance is not a Byzantine-consensus or learning proof.

## Native verification

Isolated preflight PASS; exact Rust 1.95.0 and original Cargo.lock. The
connection-budget regression is true native red then green. Setup failures
(missing offline dependency and omitted immutable fixture files in the first
transfer archive) are retained separately and are not counted as red evidence.

The first default-parallel BEP52 focused run was **113 passed / 4 failed**,
with two SQLite IOERR_WRITE failures and two pinned-chunk-unavailable failures.
A subsequent run under the same source and protocol limits, with an isolated
TMPDIR on the task filesystem and one Rust test worker, passed **117 / 117**.
The latter is a conditional test pass; it does not erase the first failures.
Independent follow-up by the security agent separated TMPDIR from thread
count: all four retained selectors fail with /tmp at one and four workers,
and pass with the task filesystem at both counts. A fresh /tmp selector
strace observed EDQUOT (122) on a file write: /tmp is tmpfs with user quotas.
This is an observed quota failure, even though global free space was about
13.2 GB. The original two aggregate pinned-chunk-unavailable failures did not
retain the inner errno, so their exact errno is not reconstructed retroactively. No
source quota or deadline was increased. The full-workspace gate is coordinated
separately on the parent integration diff. An independent default-worker
repeat on the same old binary and isolated home TMPDIR passed all 117 tests;
no `--test-threads` or `RUST_TEST_THREADS` override was used. The complete
2-by-2 controls and strace are retained by the security agent, referenced
in `quota-review/` of this delivery.

After the HOL fix, the exact original-lock source passed 1,051 DA tests
across all targets and all features, with zero failures or ignored tests;
17 separate doctests; strict all-targets/all-features Clippy with
`-D warnings`; whole-workspace format checking; and locked workspace
metadata showing 26 packages. The release observer build passed. This is
not a full 26-package test/Clippy gate: that gate belongs to the final parent
integration source and updated lock. Missing immutable fixture files in
the first all-target attempt and a missing original root fuzz module in the
first format attempt are retained as setup failures. No dependency graph,
Cargo.lock or workspace membership was changed to make these local gates pass.

## Campaign lineage and reproducibility

| Campaign | Identity | Result and treatment |
| --- | --- | --- |
| Original repository matrix | dc4bbc31; original schema; 48 rows | Retained upstream evidence, not rerun here; no nonblocking one-peer arm. |
| First matched v1 | Raw `747ed34fab643d47c9a693c44e4a94643c66f250848f6b275fa279a7768d1cde`; 36 rows | Native exit 0 and independent analysis PASS. The unused Original mode also emitted comparison metadata it could not support; this metadata bug is disclosed. |
| Corrected matched v1 | Raw `a45fa9ebb038d21c1d1c6258131cb1d7ef89e780d81d1427e4953b27bb88850a`; 36 rows | Native exit 0 and independent analysis PASS after conditionally emitting that field only for MatchedIo. Same original quotas; a separate full run. |
| HOL v2 attempt 01 | Runtime job `1a253a879db-e37d-1a2a3` | Observer stdout retained, but the wrapper failed while constructing its receipt because of a Python Path subscript bug. No native exit receipt is invented and these rows are not qualified. |
| HOL v2 attempt 02 | Raw `783d8ea8b915418949e99339f2bcda5e3a17d4ff834f48f9602efac2ea13f9d2`; 36 rows | New independent run under fresh original owners, not continuation of attempt 01. Native/runtime exit 0; 42 raw lines; 26.622964123 s; full independent ledger analysis PASS. |

The final analysis verifies source and lock hashes against the frozen source
snapshot, all 36 tuples, fixed source policies and IDs, counter continuity,
nonrefunds, byte-count agreement between client and summed source receipts,
native proxy-agreement assertions, complete ordered payload verification,
deadline monotonicity and all four final owner states. The counters are
native self-reports, not external OS tracing or remote attestation. Wrapper
and analyzer failures remain alongside successes. No data from different
campaigns are pooled. `README.md` gives exact local replay commands.

The production/test patch is 47,207 bytes with SHA-256
`c349e35f80dca2f30079b5970654b4821140d8c7f5f1cedbba2f20b70d30b50e`.
The final two-file observer patch is 9,342 bytes with SHA-256
`56d36430f99abe7e9d6049a1749c8626f66a29632548de0bde3882998ce09b16`.
These fix the demonstrated local budget and setup-liveness failures. They
do not close independent custody, hostile public discovery, model activation,
full-release scale, WAN behavior or distributed-learning consensus blockers.
