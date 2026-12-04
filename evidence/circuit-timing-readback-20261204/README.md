# Retained Circuit timing and useful-learning audit

## Source and demonstrated defect

This continuation starts at Chain PR #1064,
`74f36e5b7cfbce13dd73e98f25dd37bef06d7a94`. The observed default branch remains
`59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`; these are different source states.
The frozen producer is Hepta `e088eb8cded407557b7b22abbe4f7fabe72ef4a4`,
`scripts/cell_experiments/online_v4/circuit_bundle.py`. Its `_cost` sums
the serial node generation/decode durations and fixes internal verifier calls
to zero. Its `check_prediction` requires outer elapsed time to cover that sum
and binds the complete returned cost record.

The Chain reader recomputed calls and tokens, but accepted negative node
durations, replaced provider-duration sums, an outer clock shorter than the
serial generations, and fabricated internal verifier counts. Six new test
methods produce 39 expected assertion failures against the unchanged parent
implementation. These are untrusted archive consistency counterexamples,
not valid signed payments or evidence of remote exploitation.

The repair checks finite, nonnegative real numeric durations with exact Python
types, rejects booleans and oversized integers without conversion overflow,
recomputes the original ordered provider sum, requires the original zero
internal-verifier count, and restores the serial outer-clock lower bound.
It does not sum nested times into an additional charge. The returned work
counters remain model calls, input tokens and output tokens.

## Executed observations

| Observation | Result | Scope |
| --- | --- | --- |
| Original parent Circuit suite | 53 passed, 0.695 seconds reported by unittest | Original archived inputs after complete materialization |
| New timing methods on unchanged parent | 6 methods, 39 expected assertion failures | Negative and inconsistent archive metadata |
| New timing methods after repair | 6 passed, 0.011 seconds reported by unittest | Includes all four original cold rows |
| Circuit, intake, payment and loop suites after repair | 86 passed, 0.679 seconds reported by unittest | 59 + 7 + 12 + 8 methods; no skipped methods |
| Independent code review | No blocking finding in the scoped change | Read-only comparison with the original producer; not a second execution |

All runs above use Python 3.12 in the cloud workspace. They make zero teacher
calls, zero model generations and zero training steps. The unittest duration
does not account for acquisition, audit or publication time. The logs retain
their actual printed durations and outcomes; they are not end-to-end model
cost measurements. An incomplete sparse-input run is retained separately;
its missing raw evaluation logs are an environment/materialization error,
not a repaired production defect. The first partial clone also failed from
workspace exhaustion, after which only required text inputs were acquired.

Reproduce with the original captured inputs present:

```bash
bash scripts/project-preflight.sh
PYTHONPATH=scripts python3 -m unittest test_dev_circuit_evaluation test_dev_intake_evaluation test_dev_evaluation_payment test_dev_loop_identity -v
```

The evidence directory retains losslessly compressed parent, red and green
logs with both compressed and uncompressed hashes in `SOURCE.json`. It also
records the exact tested source-file hashes. No Rust runtime file, signed wire
domain, stored schema, work parameter, resource limit or acceptance threshold
changes. The sole development plan's current source pin is refreshed without
changing the original frozen PQ corpus or any qualification flag. Complete
Rust/Clippy/hosted qualification remains separate from these Python checks.

## Audit coverage and remaining blockers

The tree inventory covers 41,834 paths at the default branch and 42,585 paths
at this candidate; the candidate includes 36,900 evidence paths and 1,722 paths
under `trillionnium`. This is inventory coverage, not a claim to have read or
proved every line. The detailed inspection covers the retained Circuit reader,
its producer relation, associated intake/payment/identity controls, and the
named status/protocol documents below.

The inspected `config/consensus-mainline.json` still has no active consensus
implementation and leaves runtime/work qualification, public testnet, release
and production activation false. The 13 obligations in
`config/pon/joint-consensus-qualification-v1.json` remain open, including native
mapping, resource tails, target/credit, common prefix, growth, quality, delivery
and lifetime composition. The actual lifetime failure bound remains unknown.

`config/pon/model-source-composition-v6.json` handles a finite 2-4 source
development policy. Unknown common control, public reward eligibility,
prospective/independent acceptance and Shapley fairness remain false.
`qualified-task-lifecycle-v4.json` explicitly separates authenticated keys
from independent administration, genuine demand and Sybil resistance.

The retained Circuit capture used by these tests contains a 6,336-byte base
model file, a 656-byte adapter, two Cell calls limited to one generated token
each, one future record and one retention record. The checked model and fee
identities establish this small development fixture's structure. They do not
establish useful transfer between independent users or foundation-model gain.

`CELL_COMPLETE_VERSION_V1.md` binds declared model/environment manifests and
cached bytes. `CELL_ORDINARY_HOST_HANDOFF_V2.md` requires separate loader,
owner and FinalUse inputs. Neither a successful hash readback nor this timing
repair proves complete actual dependencies, tensor compatibility, resident GPU
execution, ordinary Cold/Adopt/FinalUse or prospective independent learning.

Consequently, useful-learning rewards must remain separate from raw compute
or archive consistency. The patched reader grants no additional authorization,
settlement eligibility, measured physical cost, model efficacy or consensus
qualification. Existing negative observations and production HOLDs remain.
