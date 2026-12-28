# Independent read scheduler

`read_dispatch.py` is a standard-library helper for one controller feeding a bounded pool of trusted local workers. It schedules only requests already eligible for independent execution. The caller keeps request IDs, pins, versions, reads, verification, receipt handling and result ordering. Dispatch never opens a database or performs any I/O.

```python
from read_dispatch import ReadDispatch

# Two cost buckets. Units are logical bytes and median historical service ns.
pool = ReadDispatch(2, "byte", [10, 20], [1000, 2000])
pool.begin([0, 1, 0])  # immutable request list indexed by slot
while not pool.done:
    for lane in range(2):
        slot = pool.offer(lane)
        if slot is not None:
            # In this synthetic example all reads take 1000 ns.
            pool.complete(lane, slot, 1000)
```

For actual concurrency submit once per lane. On each successfully verified reply call `complete(lane, slot, elapsed_ns)`, then offer work to that lane again. A return value of `None` means that lane is finished for this batch. A failed read requires the caller's error handling. Never send a success for a failed read. Keep each batch independent of result ordering, wait for all reads and any required write barrier before the next `begin`, and retain the same controller object to keep learned estimates across batches. A new object starts with the input estimates.

* `rr` assigns slot modulo lanes.
* `byte` orders slots by decreasing bytes, then assigns each to the least loaded lane by total assigned bytes. Input slot and lane order break ties.
* `time` offers the currently highest predicted service cost to the next available lane. Each observation updates that bucket to the integer floor of three parts old and one part measured time, with the sample clamped to half through twice the old estimate. Estimates stay at least 1 ns.
* `quick` offers the lowest estimate for the first assignment of every batch, then uses the time rule. This is a heuristic. Completion order affects subsequent assignment.

Input sizes and estimates are positive integers. Bucket keys are zero-based indices with consistent meaning across batches. All policies buffer one batch and track at most one assignment per lane. Dynamic selection scans the remaining distinct buckets for each offer. The controller expects one caller. No worker creation, retries, persistence, fee changes or permission decisions are included.

Run the synthetic tests in this directory with `python3 -B -m unittest -v test_read_dispatch`.
