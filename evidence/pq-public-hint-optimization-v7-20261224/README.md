# Bounded public ML-DSA-65 hint and encoding shape optimization

Independent diagnostic continuation of the existing R1–R3 public cost evidence. All original Rust inputs and locked release library identities are unchanged. No production source, component catalog, Cargo dependency, key, signature creation, network, retained owner or time guard changed. This evidence concerns public encoding shape only; it cannot verify an ML-DSA signature or grant authority.

## Exact hint predicate

ML-DSA-65 packed signature consists of 48 challenge bytes, 5×640 packed z bytes, 55 hint-index bytes and 6 cumulative cuts. Original Hint::bit_unpack requires cut values monotonically nondecreasing and at most 55, indices strictly increasing within each row interval, and all unused indices after the last cut zero. The R4 read-only predicate checks these constraints directly: at row r, begin is the last accepted cut; the next cut must be in [begin,55], the first index of each interval is not compared to a previous row, and every subsequent index must exceed its previous value. After six rows, remaining index bytes must be zero. Induction on these six rows establishes equivalence to the original canonical hint predicate for all 61-byte hint encodings, including repeated cuts/empty intervals. The pure predicate no longer materializes the unused hint bitmap.

R4 keeps the original R3 diagnostic work extent 32768 and full scratch scrub. R5 introduces a distinct scratchless diagnostic ABI: exact 32-byte immutable sentinel, no work writes, exact status24 and two zero reply words mandatory. The prior 32768-byte work extent is explicitly refused under R5/R6, and R3/R4 source and contracts remain unchanged. R6 retains that distinct ABI and reduces each 20-bit packed norm comparison to one unsigned interval test. For t∈[0,2^20−1], the strict condition 196<t<1048380 is equivalent to ((t−197) mod 2^64)<1048183: below 197 underflows to a large unsigned value; otherwise subtraction is exact and the upper bound becomes the stated span. Exhaustive scalar check covers every 1,048,576 possible value. Full signature verification still needs the original decoded polynomials; none of these shape predicates replaces that mathematical verifier.

Each stage ran actual direct and selfhost on the complete prior 29,386-case standard parser corpus plus a separate 161,793 public-hint interaction corpus. The latter fixes the z section of a public Wycheproof signature and covers every 0..56 adjacent-cut pair at all five transitions; all 65,536 possible byte pairs within one interval and all 65,536 across a cut; all 14,080 tail location/value controls and 396 row/boundary extremes. The independently stated mathematical hint predicate, the original locked Rust shape parser and both emitted HIA backends agreed on every case. The targeted corpus contained 106,481 valid shapes and 55,312 rejected shapes; the standard corpus 9,699 and 19,687. All eight pointer-alignment residues, exact positive reply, input and guard integrity, R4 scrubbed scratch and R5/R6 unchanged sentinel were checked. In direct oversize outer-ABI refusal, status0 with untouched output still cannot be acceptance; only status24 plus exact positive code is a successful shape predicate reply. R4 five malformed ABI controls per backend; R5/R6 six each including old work extent refusal.

## Same CPU cost and diagnostic conclusions

The same fixed release libraries, CPU affinity, public inputs, two rotated/reversed rounds, fixed sample procedure and 200ms thread-CPU budget per round are used as in the prior R1–R3 report. Values below are mean of two round order statistics, not pooled quantiles. Native and Rust counts are completed operations over two actual CPU-budget windows, not a network deadline. Full raw CPU/wall/overshoot JSON retained.

| Public test ID | Method/stage | Valid shape CPU p50/p95 μs | Valid ops ~400ms CPU | Hint-over55 p50/p95 μs | Hint-over55 ops ~400ms CPU |
|---|---|---:|---:|---:|---:|
| 135 | r4 HIA guarded | 21.433/27.209 | 18816 | 10.590/11.143 | 45120 |
| 135 | r5 HIA guarded | 10.425/13.534 | 32704 | 0.790/1.040 | 433216 |
| 135 | r6 HIA guarded | 11.140/15.659 | 33536 | 0.815/0.936 | 489280 |
| 135 | R6-run original Rust | 3.575/4.183 | 116800 | 1.825/2.286 | 207488 |
| 140 | r4 HIA guarded | 20.500/24.584 | 18816 | 8.767/10.987 | 50688 |
| 140 | r5 HIA guarded | 14.657/18.221 | 30592 | 0.959/1.012 | 543232 |
| 140 | r6 HIA guarded | 13.435/16.315 | 31488 | 0.738/0.787 | 461824 |
| 140 | R6-run original Rust | 3.918/4.349 | 108160 | 1.770/2.273 | 199296 |
| 1 | r4 HIA guarded | 21.062/22.520 | 20160 | 9.261/9.789 | 48832 |
| 1 | r5 HIA guarded | 13.286/18.099 | 28032 | 0.986/1.027 | 493376 |
| 1 | r6 HIA guarded | 13.888/15.396 | 35712 | 0.849/0.901 | 527232 |
| 1 | R6-run original Rust | 4.053/4.252 | 114176 | 1.673/1.752 | 214400 |
| 21 | r4 HIA guarded | 21.748/23.700 | 19904 | 9.246/9.674 | 41600 |
| 21 | r5 HIA guarded | 15.248/16.649 | 29248 | 0.910/1.033 | 526976 |
| 21 | r6 HIA guarded | 9.164/13.704 | 38592 | 0.957/0.990 | 479616 |
| 21 | R6-run original Rust | 3.528/4.214 | 111616 | 1.745/1.885 | 210240 |

R4 does not demonstrate a time improvement over R3 when the old scratch contract remains. R5 eliminates unnecessary public scratch writes in a separately identified read-only ABI and materially improves valid shape and early hint rejection. R6 exact unsigned interval reduces native archive size and improves equal-CPU completed valid operations in these runs, though individual p50 measurements are not uniformly improved. Early hint-over55 rejection is faster than the original Rust parser here because the latter decodes z before Hint::bit_unpack; that does not justify bypassing the original Rust authority. Valid full encoding shape remains slower than the original Rust parser; length rejection in Rust is near the timer floor and remains faster. No timing/side-channel/whole-gate qualification follows.

Selfhost archive byte sizes R3 12,414, R4 9,438, R5 9,034, R6 8,962, with single explicit borrowed exported symbol and no undefined symbols; decoded object instruction row counts 1,855 / 1,420 / 1,337 / 1,323 are diagnostic static inventory, not dynamic runtime costs. R4 negative performance result is preserved, not removed.

## Reproduce without changing any active source

Use the prior exact release library identity and public fixture. The experimental source files are deliberately stored as .hepta.txt, not registered in an active component catalog. In a fresh isolated copy, copy the appropriate probe to hia/src/crypto/pq_public_signature_shape_probe.hepta and add only the explicit include row from qualification.json to the copied components manifest. Emit direct/selfhost using the pinned compiler; link direct test objects with libc, selfhost without. Compile the original Rust shape adapter from prior immutable evidence against the exact original release ml_dsa rlib. R4 standard differential and cost use the identical R3 harnesses; R5/R6 use the separately included immutable-sentinel differential and cost harness; the extended hint interaction harness is identical for all and imports the local differential.py: copy the original R3 shape_differential.py as differential.py for R4, and sentinel_differential.py as differential.py for R5/R6. Run all tests as local public fixture tests, not network requests. The full math interval check is in interval_proof.py.

Scope: an independent evidence-only optimization study; no active verification authority, production selector, network/deadline or root-code modification.
