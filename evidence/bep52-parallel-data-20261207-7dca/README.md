# Bounded multi-peer BEP52 transfer: native implementation and observations

Base: 4f1099383d4460c5ab2a6f0d9f5633e60a3891b1, the explicit source-work owner candidate. The implementation map binds 13 production/test Rust paths and three performance-observer paths. The new entry points remain opt-in APIs; the product's default model loading path is not changed or qualified by this commit.

## Implemented contract

`CellBep52StorageParallelismV1` admits between one and eight peers and between one and 64 outstanding requests per peer. Each peer stages at most one original chunk (maximum 4 MiB). The 32 MiB maximum is original-payload staging, not a process RSS bound: frames, socket/kernel buffers, metadata, SQLite and verification state are additional. Each missing chunk has one active assignee. One mutable caller session accounts for all peers, connections, actual wire bytes, messages, refusals, cancellation and the original deadline.

Connection establishment, full metadata validation and initial unchoke admission remain serial. Once admitted, nonblocking per-peer read/write cursors are visited round-robin. A queued request cannot be accepted as issued until its entire request frame has been written. Exact piece index, offset and response length must match a live issued request. The earliest original pending request deadline remains effective through partial frames, keepalives and other valid responses; peer traffic cannot renew it.

Each original chunk must pass the original TCM1 digest and complete BEP52 subtree verification before entering CAS. An invalid or stalled peer loses its private partial chunk; surviving peers can recover that assignment. Verified cached chunks remain usable, while failed wire costs stay charged. Completion still requires the full ordered payload digest. No metadata, chunk or final-payload check is sampled or removed. The extracted preparation and connection helper bodies are byte-identical to the base, as bound by the helper-extraction receipt.

`CellBep52ReleaseSessionV2::fetch_member_parallel` checks the independent expected release plan and current loader context before reserving a connection and reuses the original release owner. It does not create a fresh session per member or peer. The separate source-work owner from the base continues to retain logical read/hash/load credits and actual CPU charges across failures and connections.

## Native adversarial controls and denominator

The focused BEP52 group has 115 passing tests and is a subset of the complete 1,042 DA all-target/all-feature tests (973 library plus 69 other), with zero failures or ignored tests. Seventeen doc tests are a separate denominator. Strict all-target/all-feature Clippy uses `-D warnings`. Cargo metadata resolves the unchanged locked graph of 26 workspace packages. This is scoped DA validation, not a full repository or production qualification.

Ten new controls cover the peer-count cap; two real TCP peers gated on both observing requests before either replies; partial-body timeout with an honest peer retaining/recovering valid chunks; seven malformed/rejected/corrupted response variants; shared aggregate actual receive allowance and retry refusal; cancellation that remains latched after the caller clears its flag; a wrong full payload digest over individually valid cached chunks; reverse-order replies with an original short tail; keepalives or unrelated replies that cannot renew an older unanswered request; and nine release members sharing one owner followed by a refused tenth connection. The release control also checks stale plan/context refusal before a connection.

The initial successful full regression is attempt04; the final 16-file regression is attempt08. Production/test Rust bytes are identical in the performance build. The earlier attempt03 printed passing test summaries but lost its terminal receipt during a confirmed disk-full incident; it remains UNKNOWN, is not counted as an additional pass, and is not rewritten. A separate unobserved read-only disk diagnostic was formally retired: future original launch was fenced, historical execution remains unknown, and quiescence was not certified. The raw byte logs, zero-byte partial receipt and runtime status/fence are retained. Attempt05's observer-only Clippy failure and attempt06's narrow lint correction are also retained.

## Performance method and open boundaries

The observer uses real TCP and a bounded full-duplex proxy. Independent readers timestamp segments for release after 10 ms and independent writers release them in order. The proxy does not impose a serial 10 ms sleep for every block. Queues remain bounded and can exert backpressure. Every completed row requires matching source, proxy and client byte counts, native original-chunk checks and a complete ordered payload digest. Source preparation runs after connection acceptance inside `serve_member`; it is included in fetch time in both arms.

The fixed payload sizes, 8 and 32 MiB, are valid synthetic tensor members in complete version fixtures, within the configured Cell/session/cache bounds. The four modes are the original single-request path, window 8, window 64 and two peers with window 64; each receives three repeats per source-accounting arm with rotated order. Each logical source keeps one unmetered release owner and one budgeted source owner for the entire payload-size experiment, across all repeats and failures. No owner is cloned, recreated or replenished between requests. The source API is synchronous with a mutable owner, so each service serializes its own admitted connections; two logical services operate on the same physical host. This does not solve service-wide concurrent admission.

All owner/aggregate limits are emitted before the experiment, including 12 connections for the primary source and 3 for the secondary source in each arm, a fixed 500-second original deadline per payload-size fixture, 5-second request timeout and 10 seconds of actual source-thread CPU per budgeted owner. Both arms reserve the same network/readback allowances. Logical read/hash credits are separate from physical I/O. Exhaustion remains a failed observation; there is no mid-run quota change.

The 20 ms configured propagation RTT is a local delay parameter, not an observed Internet RTT. All peers share a process and physical host; source pages are warm or otherwise unspecified and destination SQLite is fresh. CPU values distinguish the client thread during native fetch, each source thread during accept/serve, the budget's charged CPU scope and whole-process CPU over complete transfer. Complete-transfer time runs from client fetch start through all source completion receipts and proxy joins; goodput uses only completely verified payload bytes divided by that interval. Fixture construction, creation of the already validated release context and a redundant independent destination check are outside it; native final ordered-payload verification remains inside it.

Physical I/O, peak RSS, independent fault domains, WAN congestion/loss, model quality, production activation and globally decentralized availability are not measured. Three repetitions supply an observed median and range only, without a statistical significance claim. A window/RTT bandwidth calculation remains a conditional bound. No numerical performance conclusion is assigned before the frozen executable's actual terminal result and source/binary checks.

## Source correspondence and qualification

The current PQ correspondence and generated distributed-source inventory are refreshed by their normal tooling. Frozen PQ V1 inputs, qualification fields and HOLD remain unchanged. The evidence preserves the expected stale-map/inventory refusals and subsequent negative source-integrity controls. No previous campaign is reclassified as testing these bytes. This change grants no PoN reward, model-efficacy, consensus-security, PQ qualification or deployment gate.

The public source owner is synchronous and mutable, so each logical source serializes its admitted calls. Product admission must retain owners for complete authorized operations and bound simultaneous owners; a fresh owner per external request would reset the intended service quota. Serial setup, synchronous hashing/SQLite, cooperative CPU checks, fairness under hostile control traffic, hard CPU enforcement, durable admission across restart, production loader wiring, real WAN behavior and independent failure domains remain open. Third-party BEP52 interoperability requires a separate real-client observation; native test peers do not establish it.

## Actual fixed-matrix results

Exact source and executable are bound by the native receipt. All 48 rows passed the original content and wire-count gates. Values are median [minimum, maximum] of three repeats. The network is same-host loopback with configured 20 ms propagation, bounded timestamp queues and no configured bandwidth/loss. Source preparation is inside both arms. These results do not establish WAN, full-model or service-wide admission performance.

| Payload MiB | Mode | Source budget | Valid MiB/s | Complete ms | Client CPU ms | Source CPU sum ms | Process CPU ms |
|---|---|---|---|---|---|---|---|
| 8 | legacy_w1 | off | 0.743 [0.732, 0.744] | 10765.041 [10747.407, 10922.444] | 73.212 [69.706, 85.053] | 67.561 [65.294, 81.233] | 321.268 [304.712, 400.070] |
| 8 | legacy_w1 | on | 0.737 [0.735, 0.747] | 10860.029 [10712.116, 10882.944] | 80.199 [65.794, 80.922] | 79.896 [65.731, 84.159] | 373.820 [280.377, 381.207] |
| 8 | window_w8 | off | 5.615 [5.611, 5.629] | 1424.770 [1421.121, 1425.854] | 40.975 [39.870, 42.069] | 37.053 [35.669, 38.493] | 101.388 [101.229, 103.729] |
| 8 | window_w8 | on | 5.522 [5.516, 5.666] | 1448.786 [1411.866, 1450.428] | 43.609 [38.390, 43.646] | 39.475 [37.540, 40.746] | 116.747 [93.635, 120.896] |
| 8 | window_w64 | off | 25.762 [25.201, 26.918] | 310.539 [297.194, 317.447] | 39.108 [37.354, 41.803] | 34.248 [33.193, 34.383] | 90.617 [83.660, 97.413] |
| 8 | window_w64 | on | 25.097 [24.330, 25.113] | 318.761 [318.560, 328.809] | 40.337 [38.726, 42.158] | 34.159 [33.046, 37.155] | 97.100 [84.523, 98.542] |
| 8 | parallel_2_w64 | off | 29.692 [29.287, 30.059] | 269.433 [266.147, 273.161] | 35.655 [35.229, 36.375] | 50.650 [49.540, 51.359] | 100.279 [98.223, 105.688] |
| 8 | parallel_2_w64 | on | 29.244 [28.696, 29.489] | 273.557 [271.291, 278.782] | 38.511 [38.183, 38.750] | 50.129 [49.281, 52.268] | 103.922 [101.263, 107.721] |
| 32 | legacy_w1 | off | 0.754 [0.745, 0.755] | 42412.433 [42381.056, 42954.847] | 251.719 [248.582, 302.809] | 230.981 [223.321, 276.216] | 979.091 [938.486, 1294.572] |
| 32 | legacy_w1 | on | 0.762 [0.755, 0.767] | 41984.616 [41729.397, 42395.778] | 213.803 [181.945, 255.206] | 195.920 [164.362, 239.635] | 728.269 [525.707, 992.221] |
| 32 | window_w8 | off | 5.690 [5.624, 5.771] | 5624.098 [5545.427, 5689.959] | 175.828 [165.920, 176.588] | 156.837 [145.906, 160.008] | 468.657 [405.428, 477.901] |
| 32 | window_w8 | on | 5.810 [5.675, 5.836] | 5508.089 [5483.558, 5638.382] | 161.645 [160.377, 174.434] | 145.472 [137.094, 159.427] | 372.370 [357.774, 471.763] |
| 32 | window_w64 | off | 28.620 [27.690, 28.939] | 1118.116 [1105.792, 1155.648] | 162.167 [161.717, 180.216] | 134.470 [134.188, 143.208] | 360.565 [355.515, 390.703] |
| 32 | window_w64 | on | 28.423 [27.557, 28.805] | 1125.842 [1110.919, 1161.226] | 162.757 [157.430, 182.255] | 135.615 [132.254, 147.632] | 362.395 [344.992, 405.528] |
| 32 | parallel_2_w64 | off | 41.663 [41.615, 42.730] | 768.059 [748.896, 768.955] | 144.036 [140.304, 144.781] | 194.411 [187.211, 195.614] | 390.907 [363.669, 395.879] |
| 32 | parallel_2_w64 | on | 41.473 [40.795, 42.154] | 771.582 [759.125, 784.409] | 148.961 [140.415, 149.422] | 200.697 [196.809, 208.458] | 395.830 [395.459, 401.890] |


Machine-readable evidence: [source identity](implementation-parallel-v1.json), [native regression](attempt08-corrected-observation.json), [focused group](attempt03-bep52-receipt.json), [performance receipt](attempt07-performance-receipt.json), [performance groups and owner totals](attempt07-performance-summary.json), [current source gates](review-gates.json), [lossless raw logs](raw-logs.json).


The final 16-file regression is attempt08. Its original aggregate wrapper accidentally mixed the analyzer's 54 performance events into the native records array; the corrected native observation is derived from the six unchanged individual command receipts with every raw log hash rechecked. The original aggregate is retained, and no native exit, count or source bytes are altered. [Payload accounting](payload-accounting.md) distinguishes raw fields from executed predicates and derived chunk counts. The [ledger audit](attempt07-ledger-audit.json) independently recomputes all 48 tuples, actual before/after counter continuity, unchanged owner identifiers and original per-owner limits.

Each native supplier currently prepares and verifies the complete member before serving its assigned subset. The two-peer observation therefore uses two complete source replicas of that member; it does not establish partial-member seeding or erasure-shard availability. This explains the observed additional source preparation/read/hash work. Distinct Cell members may still live on different nodes under the higher-level version closure.

The [separate root arithmetic review](bt-multi-attempt07-root-independent-recompute.json) independently checks the 48-row formulas, source identities, per-owner continuity and final caps from the same raw bytes. Its [recompute script](bt_multi_independent_recompute.py) is preserved. This is internal evidence arithmetic PASS with qualification HOLD, not a provider-independent benchmark or external audit.

The W64 arm uses the existing blocking window API, while the two-peer arm uses the new nonblocking API. This fixed matrix measures their combined-path difference; it does not isolate the additional-peer effect from the I/O implementation. It contains no separate one-peer nonblocking arm.
