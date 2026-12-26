# Reproducible Chain component experiments

These independent development experiments target the public source at
`660e56ddb933c9a30740599d86ea932d07dc6f5e`. They do not change the selected
consensus profile, existing acceptance checks, historical evidence, release
authority, model installation or production state. Read each scope before
comparing measurements. Time, logical height, content availability, confirmed
transactions and useful model outcomes have different denominators.

| Question | Artifacts | Observed boundary |
| --- | --- | --- |
| Do the pinned inputs match? | [Historical](../../formal/pon-nakamoto-v1/joint_consensus_source_delta.py) and [V9 successor](../../formal/pon-nakamoto-v1/joint_consensus_continuation_delta.py) | Run the successor against its own reviewed tree. Neither checker discharges the consensus proof obligations. |
| Can public evidence differences be reconciled? | [Projection observer](public_pq_records/observe.py) | 208 public projections match declared redactions. Original qualification remains withheld. |
| Does the adopted model beat a second baseline? | [Paired observations](model_comparator/README.md) | The exposed four-item result changes direction with comparator choice. |
| Is block execution faster? | [Five M06 processes](m06_paired/README.md) | 180 timed pairs. No consistent gain across sender distributions and processes. |
| Can a second ledger recover the same state? | [In-memory](two_node_replay/README.md), [two-process loopback](two_process_pipeline/README.md) | 320 and 512 devnet blocks, respectively. The four-block window permits overlap. Neither is an independent WAN measurement. |
| Can two incomplete stores supply two generations? | [Rolling release](cell_rolling_release/README.md) | 12 local operations with content checks, a changed tail and disconnected cache reopens. |
| Which transport changes merit more testing? | [Two arms](cell_transport_profiles/README.md), [three arms](cell_coalesced_profiles/README.md) | 144 and 216 matched observations with small and large chunks. Patches are applied to temporary trees only. |
| Why can extra workers hurt? | [Concurrent service](cell_contention_profiles/README.md) | 360 bursts with four clients. Progress can be spread across incomplete outputs. |
| Can schedules reserve complete versions? | [Single receiver](../../formal/throughput-v1/RELEASE_CAPACITY.md), [cohort](../../formal/throughput-v1/RELEASE_ADMISSION.md), [native clients](cell_reservations/README.md) | Matched, fixed-budget, four-worker series published 58/288 without reservation and 216/288 with reservation. The 72 deferred offers remain in demand. |

## Offline readback

Use Python 3.11+, standard project dependencies, Git and a full checkout
including the referenced public evidence. Run from the repository root.
These commands inspect retained data and run regression cases. They do not
measure the hardware or rerun the native probes.

```sh
d=tests/experiments
python3 -B "$d"/model_comparator/observe.py
python3 -B "$d"/model_comparator/test_observation.py
python3 -B "$d"/m06_paired/test_paired_m06.py
python3 -B "$d"/two_process_pipeline/run.py --verify --out "$d"/two_process_pipeline/observations
python3 -B "$d"/two_process_pipeline/test_records.py
python3 -B "$d"/cell_coalesced_profiles/verify.py
python3 -B "$d"/cell_contention_profiles/verify.py
python3 -B "$d"/cell_contention_profiles/verify.py --capacity
python3 -B "$d"/cell_contention_profiles/test_verify.py
python3 -B "$d"/cell_reservations/verify.py
python3 -B "$d"/cell_reservations/test_results.py
python3 -B "$d"/public_pq_records/test_observe.py
python3 -B formal/throughput-v1/test_release_capacity.py
python3 -B formal/throughput-v1/test_release_admission.py
```

Separately, run `python3 -B tests/experiments/public_pq_records/observe.py`.
A completed diagnostic prints JSON and exits 1 with HOLD_NO_GO by design.
The V9 input revision is `800125f7ef772c33ad41270e190828332d40fea5`.
Use a separate checkout and pass its path to the successor checker's
`--root` argument. Consult that revision's original checks for qualification.
