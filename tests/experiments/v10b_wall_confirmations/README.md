# Current confirmations during native handoffs

The original view controls still match byte for byte. **883 of 1,020
additional confirmation responses** use an observation second different
from the control. The time in the answer is part of the application
observation. Changing it can change the serialized reply without changing
the view, depth, work or verdict. The [pacing experiment](../v10b_wall_release/README.md)
already supplied measured elapsed seconds during admission and activation.
This experiment adds actual calls to the existing native confirmation API
after every scheduled control read on active, pre-copy, successor and
retiring readers and on both owners after reopening.

## Observations

| Prefix + live | Period s | Added responses | Earlier / equal / later than control | Difference s | p95 ms | Worst ms | Blocks above 6 s from plan |
|---|---:|---:|---:|---:|---:|---:|---:|
| 16 + 16 | 1.15 | 75 | 75 / 0 / 0 | −120 to −44 | 79.652 | 97.603 | 1 |
| 16 + 16 | 10 | 75 | 0 / 59 / 16 | 0 to 1 | 78.797 | 84.116 | 0 |
| 128 + 80 | 1.15 | 435 | 435 / 0 / 0 | −120 to −44 | 85.049 | 95.002 | 65 |
| 128 + 80 | 10 | 435 | 0 / 78 / 357 | 0 to 18 | 85.255 | 91.784 | 0 |

One call covers 256 observations. The 1,020 responses include 756
positive batch results, with repeat and reopen queries. These are not
756 new batches. The two long services each confirm 12,800 transfers.
The short ones each confirm 2,560. Identities repeat across services.
Timing brackets include serialization, validation and measurement of
the new response. Percentiles use the nearest rank within a row.
They exclude the time from the original client demand and the path to
the sixth successor. See [first confirmation](../v10b_confirmation_clocks/README.md)
for those separate clocks on earlier observations.

For each service compare every pre-copy read with its post-copy read
at the same tip. Of 84 pairs, 77 differ by one or two elapsed seconds.
All seven short-run pairs at the matched 10 s cadence cross a second.
Of 300 paired reads on reopened owners, six pairs differ by one second.
These reflect execution order on one machine. In the retained data,
equal times at a common view and origin give equal recorded digests
and different times give different digests. Native control checks
also compare actual serialized bytes to the producer's reference.
This is a finite test of metadata and response identity.

## Reproduction

The generated [caller](query.py) takes the integer elapsed second
immediately before each additional read, adds the timestamp of the last
prepared prefix block, invokes the original library and checks every
returned item. The 768 live admission and activation arguments are
reconstructed independently. The [record reader](collect_query.py)
ties each new observation to its control, phase and two clock samples
and verifies the original output digest. Run `python3 -B test_query.py`
and compare `python3 -B compare_now.py` with `summary.json`.

A fresh run uses `python3 -B repeat.py CHECKOUT STREAM NEW_OUTPUT`
with the same pinned V10b build as the pacing experiment, then
`python3 -B collect_query.py --archive NEW_OUTPUT NEW_ARCHIVE` and
`python3 -B compare_now.py --folder NEW_ARCHIVE`. Exact times will vary.
The four jobs each have 25% of a CPU, 2 GiB and zero swap. The separate
1,100 s cap covers the 800 s input plan. No 500 s test, UTC agreement,
remote delivery, execution authority or production activation follows.
Qualification remains HOLD_NO_GO.
