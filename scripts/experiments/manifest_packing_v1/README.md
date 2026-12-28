# When to pack small Cells together

This experiment evaluates a possible placement rule. It uses the observed
single-record framing in [discovery_cost_v1](../discovery_cost_v1/README.md).
The workload, packing and publication schedule are synthetic. The test makes
no change to TCM1, TCD1 or TCV1. It does not give a group permission to
replace an independently authorized Cell.

## What actually ran

The [standalone job](cohort.py) computed interval counts on one Colab Tesla T4.
The input program SHA-256 is
`2f89b82a55be5ee6070516aef7f40e95c7febaf41caaac73188101a8cad2fa8e`.
The [archived output](counts.json) is 34,720 bytes. It records the device,
library versions and peak PyTorch allocation of 131,311,616 bytes. The
returned file matched the remote artifact manifest. The allocation was
released. No operator identifiers, model data or account material are inputs.

The GPU compares the latest publication at or before each read with the
last strictly earlier read. The [CPU reference](reference.py) instead
maintains a dirty bit, sets it on each publication, and clears it only
after a read. It shares the deterministic input generator with the GPU.
All 2,064 triples of read, publish and miss counts matched exactly, as did
the eight trace digests. The computation covers 33,816,576 interval-step
pairs. The archive contains aggregates, not individual GPU events.

## Scope and cost

Each trace starts with an empty consumer and a publication of every group.
There are sixteen logical modules with component sizes 3,644, 1,028 and
3,084 bytes. These sizes follow the
[integer model example](../native_fork_cell_v1/README.md). Here each of two
compatibility domains contains eight modules. Groups are contiguous within
a domain and at most 16,384 bytes. This gives 258 feasible intervals.
Every revision is distinct. A consumer keeps unchanged groups indefinitely.
An update to any member changes the single chunk for the entire group.
Requests are for individual components, whole modules or a mixture that
also includes full reads. The shift cohort moves from module requests
to individual requests. Each scenario has 64 fit and 64 separate test
traces of 256 steps. They use the same generator and operator.

There is one provider, one consumer, and d pinned directory services
returning the same one live record. Each publication precedes that step's
demand. Within this modeled window there is no epoch change, renewal,
eviction, retry, loss, cross-group sharing or expiration. Assume the selected
manifest IDs and group layout are independently known. The model excludes
their dissemination, consent, storage, transport headers and verification
time. Queries are paid even for warm hits. Each requested group incurs one
lookup per directory. Every changed group incurs an announcement per
directory, including versions no one requests. For d = 0 we assume a
known address, with no discovery or advertisement.

For an interval I with r reads, p publications and m cache misses, the
two-way application bytes across participants are

```math
C(I)=7257dr+10597dp+(358+|I|)m.
```

The first two terms use observed responses and encoder-derived request
lengths. The last includes a TCM1 of this fixture family, two nine-byte
reply headers and two 37-byte queries per miss. The network did not carry
these synthetic traces. GPU time is unrelated to live service throughput.

## Exact optimization and limits

For a fixed trace set, missing or cached status for an interval depends
only on events within that interval. Thus costs add for a partition.
Let F(0) = 0. For each prefix ending at j, minimize F(i) + C([i,j)) over
feasible final intervals. Removing the final interval leaves a feasible
prefix whose replacement cannot affect any later interval. Induction gives
the minimum for the specified contiguous, single-chunk problem. This
argument needs separate analysis if groups share cache capacity, connection
budgets, deadlines or a joint authorization.

In all 16 test cells the fitted solution tied the best of the three fixed
rules. With a direct address it selected 48 singletons. With directories it
selected 16 modules for point, module and shift demand, and eight two-module
groups for mixed demand. For one directory the mixed test used 636,874,774
modeled bytes for pairs versus 809,237,116 for modules and 1,930,815,108 for
singletons. A claim of improvement over the best matched fixed rule would
be unsupported.

A separate **post hoc** question is how to select one layout when the
traffic mix is unknown. [The two-scenario solver](robust.py) considers point
and mixed demand. Each prefix retains all undominated pairs of costs.
If one pair is no larger than another in either scenario, adding the same
suffix cannot reverse that ordering. Keeping one witness for an exact tie
therefore preserves the optimum. The endpoint minimizes the larger of the
two ratios to the separate fit optima. Products of integers avoid a
rounded ranking. The frontier can grow exponentially in general. The
observed terminal frontier has 35 pairs with directories, one without.
Tests enumerate all cut choices for small instances independently.

The table reports the larger test excess above the two separate test
optima. Fit selects every layout before test scoring. The choice of which
two regimes to compare was made after inspecting the first results.

| Directories | Singletons | Modules | Pairs | One layout fitted for both | Groups |
|---:|---:|---:|---:|---:|---:|
| 0 | 0% | 159.51% | 412.60% | 0% | 48 |
| 1 | 203.17% | 27.06% | 16.81% | 10.30% | 11 |
| 2 | 246.01% | 38.04% | 8.35% | 7.17% | 9 |
| 4 | 272.83% | 44.91% | 3.42% | 3.42% | 8 |

These are finite synthetic comparisons. They do not establish an advantage
on a new traffic distribution. A live release needs a typed membership
map, independently validated context and version, measured publication
schedules and a new demand trace.

## Reproduction

From this directory run the following commands with Python 3.11 or newer.

```sh
python3 -OB reference.py counts.json
python3 -OB solve.py
python3 -OB robust.py
python3 -OB test_layout.py
```

The first command recomputes every aggregate and validates the archive.
For a new accelerator run, use only `cohort.py` in a fresh directory on
a T4 with CUDA PyTorch. It creates `counts.json` once. Compare a new file
with the first command using its path. Device metadata can differ.
