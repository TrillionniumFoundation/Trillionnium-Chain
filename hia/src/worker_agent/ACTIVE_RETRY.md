# Complete active Worker retry comparison

`adapter_retry_policy.hepta` already implements the full-width saturating delay
and LLM retry predicate needed by the active Worker. This qualification adds an
independent complete-Worker comparison and a disposable native consumer. The
historical kernel and its existing fixtures remain unchanged.

## Actual source and observed behavior

The active implementation is in
`trillionnium/crates/trnm-worker-agent/src/main.rs`. It contains the actual
`backoff_delay_ms`, `exp_backoff_delay_ms`, `run_adapter_with_retry_inner`, and
`run_llm_adapter_with_retry_inner` functions. The test binds those complete
function bytes to commit `7f8a1446177e9f39050548528f77f09feba1aec1` and refuses
source drift before constructing either child workspace. Explicit retained
`*_original` declaration names and their original-only sibling calls are the
only accepted identifier substitutions. Before normalizing and checking the
frozen bytes, the guard rejects any call to an unrenamed selected wrapper from
those retained declarations. Source-integrity controls also reject changed
arithmetic and duplicate original declarations.

Both active loops skip their sleeper callback when the delay is zero. The
historical extracted LLM fixture uses different zero-delay behavior; it is not
used as the oracle for this comparison.

The original child retains every production function, concrete record type,
error type, parser, test, manifest, and lockfile. Its only original-file change
is appending one test-module declaration to `main.rs`. The appended observer
calls the real private functions through their existing operation and sleeper
injection points. It does not copy a backoff algorithm or either retry loop.

The candidate child retains the same complete source graph and replaces only
the backoff body and the LLM loop's policy expressions with calls to an emitted
HIA image. Transaction receipt parsing, exit-status interpretation, error
propagation, receipt ownership, success/failure results, and both loop bodies
remain the actual Worker code. Its LLM branch retains the original positive
delay check and updates the last error at the original point.

## Native entry and carrier

The existing private `f0` entry takes three disjoint borrowed buffers. Its
17-byte request contains little-endian `u64` base milliseconds, `u32` attempt,
`u32` retry limit, and one Boolean retriable flag. The nine-byte response contains
little-endian `u64` candidate delay and one Boolean retry result.

The Rust observer calls the actual emitted shared object in process through
NativeModule's packed `u64` byte-wrapper ABI. The later raw static carrier uses
a `u32` return and needs its own linked-image qualification. The observer checks
the packed ABI return, input identity, output suffix, unchanged scratch, and
Boolean response. Each successful native call is counted. The complete
original has zero native calls; the candidate must consume a fresh native
decision at every qualified policy point.

Both the linked image and the complete retained source tree are hashed before
and after observation. The candidate executable's dynamic dependencies are
inspected. The observer clears inherited Worker native-profile selectors and
ambient Rust/linker override variables, uses the repository's pinned Rust
toolchain, and compiles the ordinary default Cargo graph with no default
features. The candidate's private test cfg and exact native image are then
supplied explicitly.

## Corpus and retained regressions

The deterministic corpus contains:

- 814 raw backoff pairs, each executed through both actual original backoff
  functions, including zero, full-width bases, saturation thresholds, shifts
  63/64, and `u32::MAX` attempts.
- 1,380 LLM traces covering success, retriable and permanent errors, inclusive
  retry budgets, last-error identity, all concrete response fields, zero-delay
  no-sleep, and long traces through saturation.
- 2,049 transaction traces covering success, ordinary failures, terminal exit
  codes 9/10/11, execution errors, missing exit codes, receipt retention and
  replacement, exact sleeper order, and budget exhaustion.

Full-width retry-limit cases terminate early; this does not claim execution of
four billion attempts. Forbidden events after the expected terminal boundary
fail the observer if an extra operation occurs. Sleep callbacks record their
durations and never perform real sleeps.

Sixteen unchanged active regression tests run in each complete child before
the observer. Direct and pinned Selfhost must both match all original results
and complete operation/sleeper traces. No Python loop reconstruction serves as
the reference.

With the pinned compiler and Rust environment configured:

```sh
bash scripts/project-preflight.sh
TRNM_HIA_RETRY_BACKEND=selfhost python3 -B -m unittest hia.tests.test_worker_active_retry -v
TRNM_HIA_RETRY_BACKEND=direct python3 -B -m unittest hia.tests.test_worker_active_retry -v
```

This comparison qualifies the pure policy inside disposable complete Worker
callers. Static packaging, ordinary-source selection, actual linked text, and
the selected profile's full suites are recorded separately in the
[Worker decisions qualification](../../platform/worker_decisions/README.md).
Real adapter execution, timer ownership, service budgets, and package
retirement require their own gates.
