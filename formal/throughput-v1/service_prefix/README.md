# Finite prefix review for local service observations

This standalone Python 3.11+ tool reads event times and checks explicit whole-job latency and work assumptions on a finite trace. It needs only the standard library. It does not open sockets, modify a ledger, obtain keys or infer service capacity. The included example is synthetic.

## Run

```sh
set -eu
python3 -B prove_finite.py
python3 -B test_review.py
out=$(mktemp)
python3 -B review.py example.json > "$out"
cmp expected.json "$out"
```

## Input contract

Each file represents one observation horizon, initially empty, with a single monotonic timebase. Use nanoseconds throughout. Choose the job unit before recording any events. Count a job when the service obligation starts, including setup and any retries that remain part of that obligation. Do not concatenate distinct clock epochs or omit failed jobs.

| JSON field | Meaning |
| --- | --- |
| `schema` | `local-prefix-v1` |
| `clock`, `unit` | Descriptive labels for one timebase and work unit |
| `parents` | Array of arrays of earlier, zero-based predecessor stage indices. Every stage is mandatory. Empty lists denote release directly at arrival |
| `horizon_ns` | Inclusive observation endpoint |
| `jobs` | Jobs sorted by arrival, preserving a predefined order at ties |
| `id`, `arrival_ns`, `weight` | Unique nonempty string, nonnegative integer nanoseconds, positive integer number of work units |
| `ends_ns` | Absolute completion timestamp per stage. Use null if unobserved or unfinished. An observed stage requires every dependency to be observed and finished first |
| `status` | `complete` for all stages, `failed`, `refused`, `timeout` or `cancelled` for a terminal failure, `pending` for known unfinished at horizon, `unknown` for missing evidence |
| `contracts` | Candidate assumptions, expressed with integers or exact rational strings |
| `name`, `max_weight`, `burst`, `rate_per_second` | Probe label, largest admitted job L, arrival allowance σ in work units and arrival slope ρ per second |
| `cost_ns`, `slack_ns` | Arrays of nonnegative per-stage time per unit and total latency allowance. One stage with cost 500000000 and slack 0 tests a two-unit-per-second envelope |

The tool requires L ≤ σ and ρ times each cost in seconds ≤ 1. Cost zero represents a separately bounded time gate. A shared machine or link requires service assumptions that hold jointly under precisely the measured scheduling policy. Independent per-path peak rates are insufficient.

## Interpretation

A complete prefix through job j means every job up to j has finished. A later completion can precede an earlier one. At a prefix gap, the checker reports the provable prefix and classifies missing or terminal outcomes. It keeps unresolved obligations in the unmet-work count. This count can include jobs that no longer occupy any device or queue.

| Verdict | Evidence |
| --- | --- |
| `sample-compatible` | All required jobs completed. The stated arrival and stage conditions hold on this trace |
| `unresolved` | Missing or pending work prevents a complete check and no recorded condition already contradicts the probe |
| `incompatible` | A terminal failure or a recorded condition contradicts the candidate |

The maximum observed job latency is emitted only for a complete trace. Minimum required slack is computed only through a stage's complete prefix. This calculation need not characterize partial data after its first gap. Compare the full campaign before using smaller windows. Resetting σ in short windows can conceal an incompatible aggregate arrival pattern.

The checker assumes the provided event records represent service faithfully. It has no independent knowledge of timing instrumentation, clock synchronization, receipt signatures, activation eligibility, application installation or operation identity. These must be checked separately. Unit count, parsed schemas and finite observations cannot establish a long-term guarantee.

## Arithmetic

Let S(i,j) be the sum of weights from i through j. Let a be sorted arrivals. Each closed index range must obey S(i,j) ≤ σ + ρ(a[j]−a[i]). For stage v, let d[j] be the latest of its actual completions through j, and b[j] the latest predecessor completion through j, or a[j] at a source. Stage v has cost c and slack T. Its condition is

```text
u[j] = max(b[j],u[j−1]) + c·w[j]
d[j] ≤ T + u[j]
```

Initialize with u[0] equal to b[0] plus c times w[0]. Add T only after this recurrence. Inserting it at every step would change the service assumption. Equivalently u[j] is the maximum over i ≤ j of b[i] + c·S(i,j). Thus the minimum slack consistent with that prefix is the positive part of the largest d[j]−u[j].

For a path p let E(p) be the sum of T + L·c, and C(p) its largest c. The conditional delay bound is the maximum of E(p) + (σ−L)·C(p). The bound on unmet work is σ + ρ times the maximum E(p). Both use consistent time units.

To see why, expand the stage recurrence along any predecessor path. Adjacent closed ranges count the boundary job twice. Keep one slowest stage intact. Remove the final job of every earlier range and the first job of every later range. The remaining ranges partition the original jobs. Each removed job cost at most L·c for its stage. Thus the final prefix time through j is bounded by the maximum, over paths p and starting indices i, of

```text
a[i] + E(p) − L·C(p) + C(p)·S(i,j).
```

The arrival envelope and ρ·C(p) ≤ 1 give the delay bound. At time t let i be the first unfinished job and j the last arrival. Some path and k ≤ i then have t < a[k] + E(p) − L·C(p) + C(p)·S(k,i). Subtract S(k,i−1) from the arrival bound through j and use w[i] ≤ L. Pending work is at most σ + ρ·E(p) − (1−ρ·C(p))·S(k,i−1), yielding the stated bound. This proof permits out-of-order completion provided the prefix service assumptions hold.

The dynamic program in `bounds.py` computes both maxima in a topological pass. The delay term for the slowest stage can be inherited from an earlier vertex or paid at the current one. None of these implications assigns numerical values to future service commitments.
