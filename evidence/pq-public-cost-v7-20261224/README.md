# Local public verifier CPU cost and pure encoding shape optimization

Scope: exact combined public-crypto qualification source (C6CC + M05 + the combined SPKI/public-verifier patch), exact lock, pinned static HIA archives, original Rust1.95 optimized release libraries. No real keys or new signatures: all inputs are repository-pinned public Wycheproof signatures and deterministic public test-only mutations. No Node, network, owner, signing, deadline, or production configuration changed.

The local process was pinned to one logical CPU, with a 100% CPU quota. Two rounds rotate and then reverse method order. We measure CLOCK_THREAD_CPUTIME_ID and monotonic wall time; fixed-operation samples and a separate 200 ms thread-CPU budget per round. The tables report the mean of two **round** p50/p95 CPU timings (microseconds), not pooled quantiles, and the sum of actual completed operations across both budget runs (approximately 400 ms CPU with recorded overshoot). The complete JSON retains both rounds, actual wall and CPU values and overshoot. Tiny width-rejection timings are near the measurement floor. This is a single-host cost diagnostic, not a side-channel, SLA, deadline, or comparative hardware qualification.

## Valid public signature verification

| Message bytes / public test ID | Method | CPU p50 (μs) | CPU p95 (μs) | Completed in ~400ms CPU |
|---|---|---:|---:|---:|
| 0 / 135 | rust_raw | 206.877 | 225.958 | 2174 |
| 0 / 135 | rust_cached | 87.975 | 102.638 | 5591 |
| 0 / 135 | native_static_guarded | 11969.717 | 13883.300 | 37 |
| 0 / 135 | selected_rust_then_native | 11834.164 | 13590.018 | 35 |
| 0 / 135 | native_cached_guarded_diagnostic | 3390.613 | 4316.595 | 113 |
| 8 / 140 | rust_raw | 127.894 | 227.020 | 2194 |
| 8 / 140 | rust_cached | 69.981 | 94.516 | 6354 |
| 8 / 140 | native_static_guarded | 10876.526 | 13367.957 | 39 |
| 8 / 140 | selected_rust_then_native | 11210.356 | 13335.251 | 36 |
| 8 / 140 | native_cached_guarded_diagnostic | 3400.932 | 4394.050 | 118 |
| 11 / 1 | rust_raw | 145.367 | 172.373 | 2706 |
| 11 / 1 | rust_cached | 61.866 | 71.143 | 7283 |
| 11 / 1 | native_static_guarded | 10837.443 | 12498.901 | 40 |
| 11 / 1 | selected_rust_then_native | 10912.954 | 13542.183 | 36 |
| 11 / 1 | native_cached_guarded_diagnostic | 3647.809 | 4153.800 | 123 |
| 32 / 21 | rust_raw | 148.548 | 220.803 | 2430 |
| 32 / 21 | rust_cached | 47.674 | 70.858 | 6164 |
| 32 / 21 | native_static_guarded | 11989.919 | 13766.498 | 35 |
| 32 / 21 | selected_rust_then_native | 11183.020 | 12902.676 | 37 |
| 32 / 21 | native_cached_guarded_diagnostic | 3211.082 | 3965.843 | 120 |

Raw HIA is far slower than original Rust. The original retained verifier already expands/caches the public key. Existing HIA prepared-key/cached leaf is genuine and reduces HIA verification cost substantially, but it is still much slower than the original Rust cached verification. Native preparation itself costs thousands of microseconds versus roughly 100 μs in Rust. The HIA cache is public derived state (36,992 bytes; work 32,768). Wrong pin and wrong packet identity refused, and guards and unchanged cache were checked each call. Cache must be internally created, immutable and owner-held; arbitrary cache deserialization, owner concurrency/lifetime, network admission and timing are not qualified. Its native envelope alone is broader than the original 65,536-byte message cap; the probe explicitly enforces the original cap.

## Public SPKI key-ID

| Stratum | Method | CPU p50 (μs) | CPU p95 (μs) | Completed in ~400ms CPU |
|---|---|---:|---:|---:|
| valid_der | rust_keyid | 1.448 | 1.578 | 297920 |
| valid_der | native_guarded_diagnostic | 528.661 | 627.854 | 832 |
| valid_der | selected_rust_then_native | 540.033 | 657.321 | 768 |
| prefix_changed_public_control | rust_keyid | 0.011 | 0.015 | 39217216 |
| prefix_changed_public_control | native_guarded_diagnostic | 43.450 | 53.217 | 8768 |
| prefix_changed_public_control | selected_rust_then_native | 0.015 | 0.016 | 35957568 |
| wrong_width_1973 | rust_keyid | 0.011 | 0.014 | 49192448 |
| wrong_width_1973 | native_guarded_diagnostic | 40.484 | 54.474 | 10752 |
| wrong_width_1973 | selected_rust_then_native | 0.009 | 0.011 | 41039936 |

Original invalid signature and invalid SPKI controls remain early Rust refusal in the actual selected paths. The complete report distinguishes these from diagnostic standalone native checks. Never put the diagnostic extra native path into a tight network/admission deadline to claim the original cost.

## Pure signature encoding shape: two actual independent HIA experiments

The original locked ml-dsa 0.1.1 Signature::try_from accepts exactly 3309 bytes only if its canonical Hint::bit_unpack succeeds and every decoded z coefficient satisfies abs(z)<Gamma1−Beta. For ML-DSA-65, Gamma1=2^19, Beta=196, 5×256 z coefficients and 6 hint cuts with omega=55. In packed representation t=2^19−z, the strict norm is exactly 196<t<1048380. The hint cuts are monotone, bounded by 55, each interval indices strictly increasing, and unused indices zero. Reusing original HIA md_hint_decode/md_z_decode supplies the same boolean predicate with no authority. The R3 diagnostic replaces only the pure norm predicate using each group of five little-endian bytes b0…b4 to extract two coefficients x=b0+256*b1+65536*(b2&15), y=(b2>>4)+16*b3+4096*b4. For 640 groups from byte48 through byte3247, this is the same 20-bit packing and strict bounds; it does not produce polynomials and cannot replace the full verifier’s md_z_decode.

Both R2 and R3 ran the same 29,386 public inputs separately on actual direct and selfhost against the original Rust parser: 210 independent Wycheproof signatures, all 3309 byte flips, all 61 hint bytes×256 values, every 1280 coefficient position at eight exact bounds, and 11 length controls. Each backend matched all 29,386, with 9,699 shape accepts and 19,687 shape rejects, eight alignment residues and five malformed ABI controls. Shape acceptance is not signature acceptance: a changed challenge can be a valid encoding. No verifier or owner capability is created.

Retained failed R1: the first diagnostic returned status0 for successful shape, but the direct borrowed outer ABI also returned status0 without output on an oversize buffer. That failed guard control, so R1 is rejected. R2/R3 require status24 and exact positive reply words [code,0,0], output tail and input/scratch guards. On actual oversize controls direct returns0 with untouched output, selfhost returns 0xfffffffd; both fail the positive contract. No change to prior selected real verifier or SPKI positive output contracts.

| Public test ID | Valid R2 guarded p50/p95 (μs) | Valid R3 guarded p50/p95 (μs) | R3 original parser p50/p95 (μs) | R2/R3 guarded ops in ~400ms CPU |
|---|---:|---:|---:|---:|
| 135 | 97.992/115.651 | 23.390/27.023 | 3.526/4.168 | 4096/19392 |
| 140 | 101.382/119.491 | 22.081/26.088 | 3.245/3.352 | 4224/20928 |
| 1 | 94.191/118.447 | 17.959/23.343 | 3.014/3.951 | 4160/20992 |
| 21 | 99.668/116.325 | 22.526/25.311 | 2.628/3.530 | 3968/20864 |

R3 removes general bit decode and unused coefficient-store work from the encoding-only predicate. It is materially faster than the exact existing helper probe (roughly 4–5× on these four public cases; selfhost archive 12,414 bytes versus 16,486), but remains slower than the original Rust parser (about 6–9× on these cases). This is an exact bounded experimental migration leaf, not a production speed claim or a verification substitute. Keep original Rust authoritative, early shape preflight and typed error ordering; further specialized public predicate optimization plus independent whole-corpus/final-source qualification would be required before any broader use.

## Reconstruct independently

Use the exact combined source/lock and archive identities in qualification.json. Build the release DA library with the three selected features under locked offline Cargo; compile public_cost.rs.txt as a standalone optimized Rust harness with those exact actual rlibs and libc, hex, serde_json, sha2 0.10.9 and ml_dsa 0.1.1. Copy the exact existing DA cell_pq_spki_id_native/mod.rs bytes as spki_wrapper.rs alongside it. Link the already-pinned SPKI archive, the selected public-verifier bridge linked by Cargo, and a diagnostic static archive from the two existing prepared/cached HIA components, compiled with the pinned selfhost toolchain, renamed only at f0. The qualification records the emitted actual objects. Use the pinned public fixture and one logical CPU.

For each shape probe, place the corresponding *.hepta.txt in a new isolated copy of hia/src/crypto as pq_public_signature_shape_probe.hepta, and add only the explicitly recorded include row to the isolated components.json (JSON sorted keys, indent two, trailing newline). No production source/catalog changes are part of this evidence. Build direct and selfhost f0 with the pinned toolchain; diagnostic direct shared linking uses libc. Compile original_shape.rs.txt against the exact release ml_dsa rlib and run shape_differential.py on public fixtures. Compile shape_cost.rs.txt against the exact original ml_dsa/libc/serde_json/hex rlibs and renamed selfhost static probe object. Both cost executions used the same logical CPU as the original full verifier cost probe.

All sources and statistics are local public-fixture evidence; no production architecture, deadline, authentication, or side-channel qualification follows.
