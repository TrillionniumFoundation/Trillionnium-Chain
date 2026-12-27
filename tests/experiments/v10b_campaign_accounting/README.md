# Count application completions separately from acknowledgments

**The original business reader and cost reader agree across 12 attempts at
four historical source heads. All 36 original phase predicates remain false.**
The following is replay of public, retained, development measurements. No
historical executable was run. No current-source performance or production
qualification follows from this sample.

## Cross-read results

The schedule resets the same three transaction IDs at offsets 1, 5 and 9 s
of a 30 s phase. There are 108 scheduled positions, 45 observed rounds, nine
on-time validations, 36 unknown terminal outcomes and 63 unobserved positions.
Every validation concerns the first transaction. Deduplication over the fixture
leaves one distinct validated ID. Each successful observation is counted once
in the following comparison by attempt, never added across resets as throughput.

| Recorded run | Source | Confirmed / planned | Unknown | Unobserved | On-time submit ACKs / calls | History ACKs / calls | Host checkpoint calls |
|---|---|---:|---:|---:|---:|---:|---:|
| [42518203879](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/42518203879) | 1a446a79 | 0 / 27 | 9 | 18 | 63 / 63 | 45 / 45 | 435,733 |
| [42575267109](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/42575267109) | e2a02f92 | 3 / 27 | 9 | 15 | 84 / 84 | 64 / 64 | 592,495 |
| [42579873262](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/42579873262) | 097f59f5 | 3 / 27 | 9 | 15 | 80 / 83 | 46 / 46 | 459,402 |
| [42591962205](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/42591962205) | 0746a462 | 3 / 27 | 9 | 15 | 84 / 84 | 66 / 66 | 592,174 |

All nine validations occurred in baseline. None occurred in from-zero or
late-product. The two other modes each recorded 84 on-time submission
acknowledgments in 84 calls. They each observed only 12 of 36 planned rounds.
No inference of delivery or zero processing cost is assigned to missing rounds.
The validated goodput field for a complete schedule is null in every phase.
The cost reader's observed count divided by 30 and the business reader's count
divided by actual parent-phase duration have different denominators. Both
reconcile exactly to the same observation count (within rounding for the
floating-point output). The 59,319 receiver records are also distinct from
successful business results.

Within each phase, the history caller CPU, the Host checkpoint CPU measured on
invoking threads, process CPU and service accounting overlap. The replay sums
records within one scope and checks them against the matching reader total.
It never adds these four views. Across all observations, checkpoint calls
range in total thread CPU per phase from 2.186 to 5.063 seconds.
The phase process CPU less its setup counter spans 7.187–7.312 s in baseline
and 7.714–7.787 s in the other modes. All 24 nonbaseline differences exceed
a nominal 7.5 CPU seconds for 30 s at one quarter of a core. This comparison
is diagnostic only. Parent wall time exceeds 30 s, terminal observations run
past the window, and CPU accounting intervals need not coincide with a quota
period. The outer workflow service limit of four CPUs and 16 GiB describes
a different scope. The [separate nine-phase record at 81f00ca6](../v10b_full_checkout/)
is outside these 36 phases. This replay neither replaces that history nor
infers new system capacity or network bytes.

## When could parallel scheduling alone suffice?

Consider jobs of identical, fixed duration p with release times rᵢ in sorted
order, a common deadline D and m independent lanes. A job occupies one lane
without interruption. For every suffix beginning at i (zero-based), one lane
must finish at least ceil((n−i)/m) jobs released no earlier than rᵢ. Thus

    p ≤ min_i (D − rᵢ) / ceil((n − i) / m).

For sufficiency, lay out slots of length p backwards from D on each lane.
Assign jobs from latest to earliest release, one per latest available slot.
The slot assigned to i begins at D − ceil((n−i)/m) p, which is feasible by
the same inequalities. This also covers ties. A separate exact search checks
all job and lane choices over 1,353 small integer instances.

For the three offsets, the limits are 29/3, 14.5 and 21 seconds at one, two
and three lanes. The nine successful first-round start-to-terminal times
span 22.587–27.280 seconds. Even the shortest would exceed the last slot if
each job took that same duration. No later successful duration was observed.
Different tasks can share work, overlap, or have different service times.
The bound applies only to the stated diagnostic. A useful next measurement
is the marginal cost of a second completed batch under shared validation,
with scheduled lateness and all unobserved positions retained.

## Replay

From this directory use Python 3.11 or newer.

    python3 -B test_campaign.py
    python3 -B reconcile.py --source "$V" | cmp - record.json

The first performs offline checks on the packed counters. The second requires
the complete original [V10b source](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c).
It pins eight reader dependencies and four archive digests. A sparse checkout
can supply the identical archives through `--archives DIR` with run IDs plus
`.tar.xz` for the first run and `.tar.gz` for each of the others. All four
public paths are given by FILE and PARENT in reconcile.py.

The first tar contains 1,721 of 1,765 listed files with matching identities.
It builds a local identity-only selection of 51, including all three reports.
The other three use their existing 52-member retention records. Each reader
checks the specified source and report bindings. Binary bytes are not retained
in any selected set. No source receipt establishes operator independence or
execution authenticity. The first combined local launch used a module name
that also existed in the original tree. It stopped before analysis. The
distinct cost_ledger module now produces exactly the same four projections
as the earlier separate reader invocations.
