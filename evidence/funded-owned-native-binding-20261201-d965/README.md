# Native funded COST v4 validation — stage 1

This prospective stage inserts an independent Rust guard into the existing
controlled development native funded consumer, immediately before
`NativeTaskOperationStoreV2::record_costs`. Its source starts at
`2584d44e1c71d5bdb664ba9c793265c642540c6a` (PR #1050).
It does not change the public consensus or generic M12 cost acceptance rules.

## Why this stage exists

The preceding funded owned execution stage actually completed the original
Circuit inference, native reservation, COST, settlement and reopened Node/M12
readback. At source f311e000, 2,000 development units were paid with NoGain,
consumer-use false, learning bonus false and chainwork zero. That observation
and every earlier failure remain in the preceding evidence directory.

The prior Rust caller accepted the Python exit, bounded integer CPU and cost-file
hash. A caller-controlled COST and a correspondingly rehashed DELIVERY could
satisfy those checks without agreeing with the original funded attempt. This
stage makes the actual native consumer validate the complete retained relation
before recording costs. Merely adding a parallel reader would leave that charge
boundary unchanged.

## Implemented boundary

The guard in
`trillionnium/crates/trnm-pon-node/tests/native_task_operation_v2/funded_owned_cost.rs`
strictly decodes bounded JSON, refusing duplicate object keys, nonfinite
numbers, booleans/floats used as unsigned costs, unknown active schemas and
unsupported fields in the accounting records. File reads refuse links and
special files, require a stable regular-file identity across each read and
retain exact byte hashes. This is not an atomic or hostile-host filesystem
snapshot.

It binds the signed admission to the actual native contract, task, claim,
operation, candidate, paired request, source roster, CPU cap and example cap.
It rechecks the frozen model manifests and supported family, policy, retained
venv configuration when present, command, timeout and ten evaluator source
files against the bytes compiled into the native test executable. The original
policy fixed those bytes before the reservation. Runtime dependency and
installed site startup authentication are still outside this claim.

COST v4 must match the funded intent and attempt, measurement profile, operator
intent and result, collector intent/result, original deadline, source pins and
stream/event hashes. The expected caller PID is obtained from the Rust-spawned
Python process. Collector identities, unique waited births, terminal statuses,
the root, final ECHILD and corresponding events must agree. The original CPU
and wall acceptance limits remain unchanged. Fresh active paired families
have no legacy-cost fallback; the separate historical family retains its
explicit original path and cannot acquire the new validation scope.

The same candidate and request must appear in the frozen manifests, signed
native terms, two cold-arm receipts, evaluation result and delivery. The
guard checks these retained statements. It does not establish authenticated
users, prospective arrivals, remote execution provenance or actual consumer
use.

## Predeclared actual qualification

The original supported Ubuntu 22.04 lane retains the original unshare command,
Python 3.12.14, fixed original package versions, model/source pins, Rust 1.95.0
test profile and monetary/CPU limits. It builds the original native integration
test executable and requires:

1. Three ordinary strict-JSON, raw-member and active-namespace controls.
2. The original paid Circuit case, now passing through the Rust guard before
   costs and settlement; a new `RUST_COST_VALIDATION.json` must have exactly
   the intended epoch and false CPU-reconstruction fields.
3. The original genuinely signed model-mismatch refusal before owned dispatch.
4. A new real post-execution negative: run the original model successfully,
   increment COST.cpu_ns by one, and recompute DELIVERY.cost_sha256. The old
   outer hash/cap checks must be satisfied; the Rust guard must refuse
   `OWNED_COST_COUNTERS`. After cold reopening Node and M12, costs, completion,
   delivery and payment remain absent, the checkpoint/native funding row are
   unchanged, and all 2,000 units remain reserved. No refund is asserted.

The negative emits `NATIVE_COST_REFUSAL.json` and returns before any
`record_costs` or settlement call. The positive uses only the guard's returned
CPU. All original archives remain read-only; every new successful or failed
execution must be retained at its exact source commit and tree.

The initial local build actually compiled the original profile in
179,349,043,471 ns and passed three new ordinary controls plus four original
native namespace/archive compatibility cases. Its guard SHA-256 was
`74c37b634b6662cc878b8d5d9454f87aaaf272b1dfa2f86a15e62407cd5c4a21`.
The subsequent explicit raw frozen-member/family binding is a different
source change. Local controller status remains UNKNOWN despite the retained
complete command results; its operation was not replayed with a new key.

At the initial publication of this stage, the new native paid and refusal
outcomes are **not yet qualified**. Existing f311/2584 successes are not relabeled
as this stage's execution. Qualification records will be added after actual
runs.

## Measurement and authority limits

The preceding measurement v2 does not retain the caller's raw kernel wait4
timeval integers. Its charged CPU is therefore cross-checked between records;
this guard does **not independently reconstruct that CPU**. The collector's
per-child floating rusage rows are checked as bounded statements and are never
added to the already inclusive charged result. Multiplying their binary64
seconds by a million would not recover original kernel integers.

The new sidecar epoch is `trnm-funded-owned-native-cost-validation-v1`.
It keeps `raw_caller_wait4_timeval_available=false` and
`charged_cpu_independently_reconstructed=false`. Execution provenance,
site/dependency closure, physical/full-pipeline cost, consumer use, useful
learning reward, consensus credit and production activation remain false.
The existing native measurement commitment is the COST hash; this sidecar is
not a new consensus proof or a generic M12 admission rule.

A separate later measurement epoch must capture raw integer timeval values
from the real wait4 call before native integer reconstruction can be claimed.
That epoch needs its own actual paid, NoGain and rejection qualification.
It must preserve single-wait ownership and avoid counting already waited
descendants twice.

The original tiny GPT-2/LoRA authored Circuit remains the original family.
It is not the native Q24 Cell, does not train a foundation model and does not
establish useful-work rewards merely by paying a development inference fee.
