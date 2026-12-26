# Legacy admission and activation commit timing

The [earlier receiver experiment](../receiver_costs/README.md) could time direct
commits only in the authenticated backend. This isolated Legacy experiment
measured **16 admission commits and 16 activation commits** for each of 16
instrumented histories. Two distinct durable outcomes were observable between
those operations. Combining the transactions would change the current API's
recovery semantics.

## Minimal instrumentation

[metrics.patch](metrics.patch) is a reproducible diff against
[8c667df1](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/8c667df1eb241ad9ad45a41912f101821ff531ac).
It is applied only to a temporary copy. Two conditions enable the existing
commit timer for admission persistence and shared atomic commits when the
original Legacy diagnostic switch is on. The experimental output is explicitly
relabeled. Existing reorganization instrumentation is left intact.

In [store.rs](../../../trillionnium/crates/trnm-pon-node/src/store.rs) the first
site at lines 5417–5427 follows full transaction readback. The second at
6166–6177 handles the atomic path used at 6303–6348 by direct extensions.
The [native timer](../../../trillionnium/crates/trnm-pon-node/src/store/native_authenticated/history_arithmetic.rs#L491)
records the actual commit call and its outcome. No commit, validation,
rollback, active-pointer, event, owner or synchronization statement changes.
The experiment adds no public interface. Its timer is disabled by default.

## Matched measurements

Each temporary recipient uses one execution worker and one confirmation
batch per due height. Ten transfer blocks and six successors reproduce all
earlier packet IDs and sizes. Each of the eight rounds per load includes
four arms, each appearing twice at every order position. The baseline
library and its modified twin are compiled independently with identical
flags and 20 identical dependency artifacts. The caller is identical.
Both loads use a completed local source. Every timed run opens a fresh
destination and reopens it after the last check.

The four arms are the original library and modified library, each with
the existing switch off and on. Only **instrumented-on** records direct
commit intervals. Unentered counters in controls convey no time estimate.
Wall time covers decode, admission, observed activation, confirmation and
individual checks. The verifier also reports times including full serialized
observation comparison and cleanup. The prior [checks](../receiver_costs/observer.rs)
are reused, including complete per-transaction agreement with the source,
six successors, work 12 and absence of finality or execution authority.
All 64 timed runs matched the reopened source state, generation and tip.

| Transfers per populated block | Median path ms | Median commit ms | Median commit share | Range of shares | Commit thread CPU / path process CPU |
|---:|---:|---:|---:|---:|---:|
|64|125.47|19.91|16.11%|15.17–76.95%|2.50%|
|256|637.94|414.68|65.39%|60.33–67.60%|3.38%|

These are eight instrumented observations per load. Shares use within-run
ratios. Calling-thread CPU during commit is compared with total process CPU.
Elapsed intervals include scheduling and waiting in the commit API. They
cannot identify physical sync duration or isolate a causal effect of batch
size. The two disjoint commit intervals already occur inside the outer
stage times. Adding them again would double count.

## Did the timing change performance?

Each entry is the median of eight paired percentage changes, defined as
100 times the new duration divided by the comparison duration, minus 100.
Positive means more time.

| Comparison | 64 wall | 64 CPU | 256 wall | 256 CPU |
|---|---:|---:|---:|---:|
|Modified on versus modified off|+1.05%|+0.84%|+0.94%|+1.47%|
|Modified on versus original on|−0.16%|−0.29%|+1.35%|+2.11%|
|Modified off versus original off|+0.14%|+1.50%|+9.90%|+1.61%|
|Modified on versus original off|−0.69%|+0.37%|+10.31%|+0.79%|

The first row includes any existing diagnostic-switch cost. The second
holds that switch on. The third checks build and run variation even with
direct timing disabled. The within-binary wall changes range from −71.74%
to +320.34% for 64 and from −13.95% to +30.46% for 256. This variability
precludes a precise overhead estimate. The observed fractions apply only
to the instrumented runs on this host.

## Why a single commit changes behavior

The initial [pilot](pilot.json) failed at height 1. Its observer incorrectly
expected an ordinary reopen to leave the old tip active. [Node open](../../../trillionnium/crates/trnm-pon-node/src/store.rs#L2335)
calls [recover](../../../trillionnium/crates/trnm-pon-node/src/store.rs#L6814),
which selects and activates the recovery target on this profile. The pilot
is excluded from all timed cohorts.

Eight separate untimed histories repeated a clean close after admission
at heights 1, 7, 11 and 16, giving **32 restart checks**. Immediately
before each close the new packet was readable byte for byte and the old
complete active state was unchanged. After reopening, the packet still
matched and the entire active state matched the independently activated
source at that height. Generation advanced exactly once. The caller then
performed the ordinary observed activation and confirmation checks and
reopened the final state. This is evidence for direct clean recovery.
It does not cover power loss, competing branches or other profiles.

Delaying admission persistence until activation would lose the intermediate
durable packet. Publishing earlier would change the old active view.
Removing either boundary therefore lacks an equivalence argument.
The same-tip confirmation batch already reaches the one-call minimum for
the distinct requests here. No additional read or write elimination is
demonstrated. A next experiment could isolate storage contention while
holding both durable operations and their readbacks fixed.

## Reproduce

From the project root with Python 3.11 or newer, use the standard library.

~~~sh
bash scripts/project-preflight.sh
python3 -B tests/experiments/legacy_commit_observation/test_observation.py
python3 -B tests/experiments/legacy_commit_observation/verify.py
~~~

[build.py](build.py) copies 1,746 pinned public inputs and compiles two
temporary default-feature Node libraries. [build.json](build.json) binds
both source trees, compiler options and library digests. The observed run
read the original Cargo dependencies by exact fingerprint. Its temporary
directory measured 269,428,323 bytes at completion and was removed.
[measure.py](measure.py) controls ordering and labels. [receipt.json](receipt.json)
binds both callers and the exact output lines. [reference.jsonl](reference.jsonl)
and [checkpoints.jsonl](checkpoints.jsonl) preserve packet identities and
restart evidence. The [64](64.jsonl) and [256](256.jsonl) files contain
ordered timing records. Totals sum the previous receiver's 20 fields
over heights. Each SQL site reports entered count, wall nanoseconds,
calling-thread CPU nanoseconds and unknown CPU calls. Null times indicate
an unentered site. [summary.json](summary.json) retains the paired ranges.

The optional native reproduction on Linux with Rust 1.95.0 accepts a new
external output directory. With `--cached-deps` it reads matching original
artifacts. Without that option it first builds locked dependencies offline
in a fresh temporary target, which requires additional disk space. Only
the cached route supplied the recorded measurements.

~~~sh
d=tests/experiments/legacy_commit_observation
RUSTUP_TOOLCHAIN=1.95.0 python3 -B "$d/reproduce.py" --out "$OUT"
python3 -B "$d/verify.py" "$OUT"
~~~

No public network, production setting or qualification decision is changed.
