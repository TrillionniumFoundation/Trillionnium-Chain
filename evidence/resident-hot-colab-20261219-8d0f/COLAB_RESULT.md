# Same-task resident snapshot: observed Colab CPU run

The [complete original Colab output](colab-result-original.tgz) retains all 15 outer members and the complete 56-member Desktop build packet. The [independent data review](root-data-review.json) and [independent archive review](root-archive-review.json) retain their separate scopes. A later execution does not rewrite the historical build-only flags in the [build record](README.md). The [representation record](result-representation.json) binds the complete packet and the two review identities.

The native result records six cases on the unchanged production source `358568c4b1c409bb6aea861235f0a465dca8cc5d`: three cohorts at each of two tensor sizes, 8 MiB + 252 B and 16 MiB + 252 B. Each case admits one complete release snapshot, makes one checked first use and four later uses of the same admitted handle, then destroys the handle and resident pool. The observed record has 30 checked computations, including 24 hot reuses, and 50 JSONL records. The original owner, 120-second case deadline and readback accounting are preserved; the two-attempt ceiling is unchanged and the successful path charges one completed readback per case.

The experiment uses a prefilled local CAS. It performs no download, source serving or WAN traffic. The store is closed before all computation callbacks. It tests repeated use of the existing local snapshot API on a synthetic F32 fixture; it does not execute an ordinary Hepta CURRENT/withdrawal/generation/FinalUse owner, load a complete trained model, train a neuron, or establish model quality.

## Measured scope and denominators

Each checked-compute interval includes the original `with_local` compute callback, typed element reads, all-element input/output checks against independent integer algebra, three SHA streams, shape/dtype/composition/environment checks, and a second owner-bound `with_local` recheck before success returns. It is not a bare ML kernel measurement. The 30 count refers to checked computations, not the total number of underlying API invocations.

The table uses three separate cases per size, with no statistical independence assumption. The hot column first takes the median of four hot calls inside each case and then the median across the three cases; the twelve same-size hot calls are not treated as twelve independent material samples. All values are wall-clock seconds, with observed case minimum/maximum shown for the hot column. Three case positions on one allocation do not establish a population tail bound.

| Tensor payload | Fresh admission phase sum, median | First checked computation, median | Same-case hot median, then across cases | Original case wall time / 5, median |
| --- | ---: | ---: | ---: | ---: |
| 8 MiB + 252 B | 0.351352812 | 0.218474806 | 0.207289604 [0.202507189, 0.364371878] | 0.283356839 |
| 16 MiB + 252 B | 0.679637814 | 0.422224555 | 0.4170452525 [0.412087987, 0.419559206] | 0.5603662178 |

Fresh admission is the sum of the measured complete readback, pool construction, model/environment cached preparations, typed snapshot admission and store close. The original case interval additionally includes store/owner creation, the five checked computations, handle/pool destruction and intervening bookkeeping/output. Fixture creation and initial snapshot construction precede that case timer; final case JSON construction/output and fixture destruction follow it. Those costs remain inside the separately monitored native process. The case-wall/5 column is a bounded five-call amortization, not authorization for indefinite reuse.

The narrower sum of individually timed admission/computation/destruction phases, divided by five, has medians 0.2789923386 and 0.5538629654 seconds. It deliberately excludes store/owner creation and residual work, so it must not replace the broader case-wall/5 denominator without that qualification. No phase timings are added to an enclosing interval that already contains them.

The native command records 20.261748972000078 seconds of wall time, 18.666021999999998 seconds of process CPU and 64,937,984 bytes peak RSS (61.9296875 MiB). These process-wide quantities cover the whole command and cannot be assigned to individual phases. The wrapper's 23.77110876000006-second enclosing time has a different boundary. This run cannot be compared numerically to the earlier separate partial-release allocation as a controlled speedup experiment.

## Source and retained evidence

The observer is 21,135 bytes, SHA-256 `dbb4f42ef6570ad8c27ca1944f4899cfdace7112df6a20e5f86b86529f5ae272`; the executed ELF is 3,743,848 bytes, SHA `51d73350b2516e218797823d5bdeab88764d1d11aeafc3c84ad5492d138e332a`. The complete 56-member original Desktop build packet is fixed in published `7d76632f4eb9c729498749f4b5cd447d4b34e5d2`, SHA `3c2f73cd0359da218d23dddb6e98175d1dc769d20ba1292f2cb702dff8fa1ea2`. Its original lock/profile, 29/186/186 Cargo graph and 2,915 before/after source hashes retain their own build scope.

The complete original Colab output packet is 3,636,383 bytes, SHA `4f8ca94085c169fa31558d6a160017a40d9fcd41d8e8028c48698d8c402f12c4`, with 15 outer members and the complete inner build packet. Independent publication readback verifies every outer/inner manifest entry, original input identities, actual ELF/gzip, the resolved graph and before/after source inventory. The original observations JSONL is 133,933 bytes, SHA `663396e754a00272fb22207dee6d735bb54455db86538d8a138da05a55476598`; the data reviewer independently reconstructs complete integer/F32 reference streams and container/snapshot bindings, and checks all 50 records and timing sums. It does not rerun the native observer.

The first v1 build failed at the final JSON macro's default recursion limit with Cargo 101; it did not run this observer. The complete failure packet remains unchanged. Revision v2 split only final reporting objects after the case timer, with no production, compiler-limit, deadline or validation relaxation. Its build-only false flags remain historical build facts; the separate new native result records the actual execution.

The original command exited 0 with no timeout and an empty stderr; the complete stdout equals the retained observations JSONL. The effective CPU allocation used no GPU. Network TPS, independent-operator availability, ordinary Hepta FinalUse, training value, quantum work hardness and production qualification remain unclaimed. The original Colab 32 MiB file ceiling, 600-second plan and 540-second runner limit remain unchanged.
