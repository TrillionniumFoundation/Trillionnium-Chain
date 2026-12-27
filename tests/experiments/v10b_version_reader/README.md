# One immutable application reader per pinned pair of local releases

The [previous experiment](../v10b_version_cost/README.md) showed that saving prediction rows can cost more than it saves when each additional call rechecks 3,855 coefficients. This follow-up moves stable model preparation to the lifetime of a single consumer object. **In the predeclared full-file comparison, the new reader reduced paired median wall time by 13.69% and CPU time by 13.80%.** It was faster in six of eight timing blocks. The slowest block took 26.37% longer. Reopening for every file cut the median improvement to 6.60%, with one pass order showing a slowdown.

This result concerns a Python application consuming a pair of previously confirmed local development releases. It provides no evidence about consensus throughput, model quality, eligibility, payment, distributed storage or new tasks. No original validator, oracle source, eligibility test or admission path changes.

## Where this reader can be used

[Reader](model_reader.py) takes two already approved bindings and the paths of their model files. Each binding carries a network, family, release and artifact identifier. The driver reconstructs old72 and new72 and checks both publication orders in the original [local window history](../model_window_retention/README.md). The caller must independently verify the ledger, current version, confirmation, permitted access, validity interval and any external acceptance rules before handing the pair to the reader. The reader verifies artifact equality and canonical bytes. A binding does not prove a release is current or authorized.

The lifetime is one synchronous local session under a stable externally selected pair. Every prediction names its binding. There is no external fallback, shared mutable weight buffer, deserialized prepared state, automatic switch or cached output. While this session remains valid the application can read the bound versions repeatedly. Close and freshly open the pair on a release change, access change, authority change, expiry, rollback, restart, replacement or uncertainty about continuing validity. A service that promises immediate file updates or mid-operation revocation needs separate coordination. The code does not observe changes to disk or permissions while the reader is open. In-flight calls, untrusted callers, concurrency, process isolation and secret erasure are outside this experiment.

Every open reads two 7,758-byte ILM3 files, calls the original canonical decoder and compares the original artifact identity for each. The pair is made available only after both checks. The application publishes a read-only mapping with frozen bindings and prepared values. Version-specific matrices are tuples of tuples of immutable integers. Enabled expert indices are in increasing order. Closing discards the reader's references. No prepared object is saved or shared with the next reader. These are invariants of ordinary local use within one trusted interpreter.

### Why predictions match

Let V be the tuple returned by the [original decoder](../../../formal/pon-nakamoto-v1/model_evolution_oracle.py) and m the decoded mask. The decoder checks the entire tuple and re-encodes it, including the mask check. Rechecking V and m in the original prediction entry point is deterministic. These values cannot change in a frozen representation. The reader forms the same five consecutive 771-entry slices and selects the same enabled slots from m. Iteration over a tuple in place of a list leaves the order and first-maximum rule unchanged. The [driver](measure_reader.py) checks that the source from result initialization through the return statement matches the original row body exactly and that both dimensions match. Every row still runs the original feature bounds, bias checks, router, expert, base logits and tie handling. Equal rows and states imply equal predictions. Equal prefixes then imply equal subsequent request boundaries and final decisions by induction on the fixed scheduler.

For P openings and Q prediction calls, the original path makes 6P + Q coefficient scans. The reader makes 6P. A canonical decode checks the tuple once and the round-trip encoding once. The separate artifact comparison encodes it again. Each opening handles two models. Q scans disappear only in the application-reader treatment. Model preparation and the final output are still paid for, and fresh checks for each opening remain mandatory. This reasoning gives an exact count on this source revision. It provides no authorization to skip checks in a native protocol call.

## Fixed comparison

The [plan](PLAN.md) fixes the source, schedules and timing before measurement. Every pass traverses 29 files and returns 390 predictions in the original order. The parent is always queried first for that file. The four policies retain the strict two-class eligibility test from [the earlier transfer study](../v10b_version_net/README.md). All select the child for nine files with 145 outputs. No per-file target labels enter the application.

* **row** requests each prediction separately for both versions.
* **full** requests the entire file once per version.
* **initial** declines the child up front on seven files where the parent counts already rule out a switch. Every other file uses one child call.
* **batch1** uses the original earliest conclusive decline rule. Its 79 child calls read 331 rows. The common parent contributes 29 calls and 390 rows.

A means the unmodified oracle on every request. B means the prepared reader with the same input and request schedule. Each condition has eight adjacent four-pass timing blocks alternating ABBA and BAAB by traversal position. Eight cyclic rotations balance every condition over all positions. Within a block divide the two B wall times added together by the two A times added together. The CPU ratio uses process CPU in the same way. Each order occurs four times. All 256 measured passes, including slower outcomes, are present. The results come from one shared local host running Python 3.12.16.

The suffix is maximum files per opening. Suffixes 29, 8 and 1 correspond to one, four and 29 openings. Counts include both models. A and B milliseconds are individual-pass medians. The paired wall and CPU columns are medians of the eight ratios. Total is the ratio of summed wall times. Max is the slowest B-to-A block ratio. Different rows use separate blocks. The table does not establish a paired causal effect across rows.

| Policy / cap | Calls | Predictions | A ms | B ms | Paired wall | Total | Paired CPU | Max | B faster |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| row/29 | 780 | 780 | 449.747 | 152.784 | 35.06% | 36.53% | 35.09% | 47.63% | 8/8 |
| full/29 | 58 | 780 | 175.222 | 148.347 | 86.31% | 86.81% | 86.20% | 126.37% | 6/8 |
| initial/29 | 51 | 765 | 163.982 | 146.312 | 89.51% | 92.19% | 89.48% | 102.65% | 6/8 |
| batch1/29 | 108 | 721 | 174.265 | 134.857 | 82.59% | 82.36% | 82.67% | 114.23% | 7/8 |
| full/8 | 58 | 780 | 183.656 | 154.429 | 86.06% | 82.01% | 86.75% | 102.09% | 7/8 |
| batch1/8 | 108 | 721 | 182.407 | 143.821 | 77.95% | 77.61% | 76.77% | 97.80% | 8/8 |
| full/1 | 58 | 780 | 256.504 | 234.598 | 93.40% | 93.86% | 93.94% | 121.68% | 5/8 |
| batch1/1 | 108 | 721 | 253.676 | 222.386 | 85.45% | 80.55% | 85.66% | 135.81% | 7/8 |

The largest gain is against single-row calls, a costly baseline. For a consumer already doing whole-file reads the primary result is the relevant comparison. Batch1 retained the earlier 79 child calls. Its result reflects the changed object lifetime under the same schedule. No new evidence shows that changing the batch policy alone would have produced this gain.

### Open, read, serve and close

Wall times cover local input reads, original decoding and artifact verification, construction of the in-memory map and optional prepared values, serving, collecting request records, choosing outputs and closing every reader. They exclude fixture generation, source verification, grouping, final checks against reference output and writing the reports. Files were newly materialized in a temporary directory and may have been in the OS cache. Reopening is a fresh logical reader with full revalidation. There was no attempt to simulate cold physical storage.

The next table uses per-stage median milliseconds for a complete pass. Phase sums in the raw observations are exact including an outer residual. Marginal medians need not add. ABBA and BAAB are paired wall medians for the two pass orders.

| Policy / cap | Scans A → B | Read B | Decode and compare B | Build B | Serve A | Serve B | Close B | ABBA | BAAB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| row/29 | 786 → 6 | 0.093 | 2.740 | 0.051 | 446.978 | 149.263 | 0.018 | 39.39% | 35.06% |
| full/29 | 64 → 6 | 0.100 | 2.595 | 0.048 | 172.484 | 145.709 | 0.018 | 78.90% | 88.61% |
| initial/29 | 57 → 6 | 0.096 | 2.745 | 0.047 | 160.737 | 141.929 | 0.018 | 89.09% | 89.71% |
| batch1/29 | 114 → 6 | 0.102 | 2.603 | 0.045 | 171.404 | 132.096 | 0.017 | 86.54% | 82.59% |
| full/8 | 82 → 24 | 0.407 | 10.116 | 0.174 | 172.839 | 143.490 | 0.063 | 84.64% | 86.76% |
| batch1/8 | 132 → 24 | 0.393 | 10.138 | 0.175 | 171.311 | 133.545 | 0.062 | 71.51% | 85.45% |
| full/1 | 232 → 174 | 2.689 | 75.921 | 1.284 | 175.167 | 151.817 | 0.431 | 105.24% | 83.48% |
| batch1/1 | 282 → 174 | 2.434 | 76.201 | 1.266 | 175.995 | 139.660 | 0.403 | 76.17% | 91.19% |

For full-file scoring, revalidation of the two version identities and canonical bytes moves from roughly 2.6 ms to 75.9 ms per pass as the application opens each file separately. Both arms pay this cost. The most frequent reopen uses 449,964 logical input bytes per pass, compared with 15,516 for one opening. In the full/1 ABBA subgroup B took 5.24% longer. Variation within and across orders precludes a fixed speed claim for a production service.

## Positive readback and limits

Within each timing block, we retained the exact order of request roles, input positions and predictions in memory. After every pass the driver compares this entire trace, including unused child prefixes, and all decision and output bytes against the previous oracle results. Across 256 passes these comparisons cover 42,528 calls, 193,536 intermediate prediction rows and 2,240 openings. [The profile](sample/profile.json) preserves trace digests. Separate setup counters measure fresh decode and artifact comparisons on every opening, direct oracle calls for A and input-check calls for B. A second interpreter reconstructed the fixture files and matched the setup readback.

The additional [mask-change check](mask_reopen.py) uses both confirmed models of [the separate historical network](../model_chain_replay/README.md). It does not merge the two networks or time this additional case. The mask changes from 7 to 2, restricting enabled indices from all three slots to just slot one. The consumer reads first, second and first again for each file, then closes and reopens with fresh checks and three-row chunks. Both 87 full-file calls and 420 chunked calls yield the same 1,170 predictions, all checked against the original oracle. [The recorded result](masks.json) contains no source rows or target labels.

No statistical independence across the reused files or timing blocks is assumed. A practical next check would measure the application with its own authorization, revocation and reader-lifetime management, which are not present here. Any such costs remain outside the measured effect.

## Reproduction

Keep the earlier version-cost and version-net studies and their pinned dependencies as sibling directories. From this directory the offline readback and four offline checks use the standard library. With the public Git objects, dependencies and existing formal configuration specified in the previous study, set REPO to the checkout and use the source checks. No command writes to that checkout.

~~~sh
python3 -B check_reader.py | cmp - summary.json
python3 -B test_reader.py
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B test_reader.py --repo "$REPO"
python3 -B measure_reader.py --repo "$REPO" --verify sample
python3 -B mask_reopen.py --repo "$REPO" | cmp - masks.json
~~~

A fresh timing run uses a new directory. Expect timing values to differ.

~~~sh
work=$(mktemp -d)
python3 -B measure_reader.py --repo "$REPO" --out "$work/results"
python3 -B check_reader.py "$work/results"
python3 -B measure_reader.py --repo "$REPO" --verify "$work/results"
~~~

Each [rotation](sample/rotation-0.json) contains condition index, order and four observations. Each observation holds wall, process CPU, read, decode and identity, build, serve, close and residual nanoseconds. [Summary](summary.json) records median and total nanoseconds per arm. Ratio arrays contain minimum, median, maximum and aggregate ratios in parts per million. The [tests](test_reader.py) enumerate the retained request schedules, recompute paired comparisons by inner and outer positions and independently repeat both source histories when the checkout is given.
