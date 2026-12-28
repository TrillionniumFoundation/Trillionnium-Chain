# Small first read and byte-balanced queues

`lead_dispatch.py` schedules a finite batch of independent reads on a bounded pool. It neither authorizes reads nor touches databases, processes, clocks or the network. Use one controller and a stable list of eligible requests. Provide estimated logical sizes in bytes for each class of request. The example uses class indices 0, 1 and 2.

```python
from lead_dispatch import LeadDispatch

d = LeadDispatch(2, [2048, 8192, 256])
jobs = [0, 1, 2, 1]
d.begin(jobs)
returned = {}
while not d.done:
    for lane in range(2):
        slot = d.offer(lane)
        if slot is not None:
            # In this synthetic example every read returns the class index.
            returned[slot] = jobs[slot]
            d.complete(lane, slot)
assert [returned[i] for i in range(len(jobs))] == jobs
```

Submit one slot per lane, starting with lane zero. A slot is the index of the request within this batch. For concurrent use call `complete` only after the worker has read and verified the complete result, then immediately offer work to that free lane again. A return value of `None` means that no unassigned request is left for this lane. `done` requires all successful replies. Keep errors, cancellations, and retries with the caller. Never acknowledge a failed job. Wait for the writer barrier and the completion of every slot before beginning another batch.

The first slot is a smallest request. Remaining requests are sorted by decreasing size, with earlier arrival breaking ties. Each goes to the lane with least assigned weight, ties to the lower lane. Each worker takes its own queue head. When its queue is empty it can take the head of the queue with the largest total remaining bytes, excluding in-flight slots. This method can change completion order. Reconcile results by slot and the original request identity.

For n jobs and k lanes, setup takes O(n log n + nk) time. A local offer and completion use constant time. An empty lane scans k queue loads. State is O(n + k) plus the size table. Sizes are a proxy for work, without a latency guarantee. Per-request deadlines, dependencies, fairness across streams and admission rules are outside the scheduler.

Run `python3 -SB -m unittest -v test_lead_dispatch` in this directory for five deterministic synthetic examples.
