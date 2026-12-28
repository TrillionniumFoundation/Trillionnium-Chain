# Fixed-trace service windows

Offline Python 3.10+ timing model. A recorded observation is one milestone,
such as the first successful local confirmation in a complete run. The server
can remain occupied after observing it. A receipt, finality and execution
authority are separate facts. This calculation has no authority over any of
them and never changes a deadline.

Run from this directory.

```sh
python3 -ISBO service_windows.py example_service.json
python3 -ISB test_service_windows.py
```

Use one unit of time throughout, for example integer nanoseconds. For each
successful trace, enter [start, epoch, recorded, exit] from one monotonic
clock. Timestamps may be relative to each individual start. The order of the
array is the hypothesized order of services. Do not subtract samples from
different hosts. The epoch is the start of the measured interval in that trace.
The example is synthetic. It contains three traces where the elapsed time to
the recorded milestone is less than 5 from the epoch. The first trace takes
6 from process start. Increasing the gap between jobs cannot make that first
process fit a strict 5-tick budget.

Always report missing and late observations separately. An unrecorded event
does not have a measured service time. In particular this script cannot turn a
subset of successful traces into an availability or success-rate estimate.

## Three fixed service models

Write (a,u) for the time from service start to observation and the time to
release the resource. For all views 0 <= a <= u. Choose the view before
interpreting a model.

* epoch_only assumes setup and cleanup take no time and releases on observation.
* epoch_to_exit excludes setup and retains the resource through exit.
* process_to_exit includes the measured setup as well.

These are serial single-server scenarios. All gaps, work times, observation
durations and jitter are integer ticks. The server starts idle, never idles
when work is available and processes ties in input order. Durations stay fixed
when the arrival calendar changes. The model permits a separate perturbation
of every arrival, including every repeated copy of a trace. No measured
scheduler, queue capacity, clock drift or future service guarantee is inferred.

## Derivation

Let the actual arrival be r[j] = j*g + e[j] with |e[j]| <= J. Restrict g >= 2J
so the order is preserved. Start time s[0] is r[0]. For each later job,

```
s[j] = max(r[j], s[j-1] + u[j-1]).
```

Induction gives the response from actual arrival to observation as the maximum
over i <= j of r[i] - r[j] + sum(u[i:j]) + a[j], excluding u[j]. The i=j
term is a[j]. For every i<j, the worst difference in perturbations is 2J.
It is attained by delaying i and advancing j. Bounding every interval is
necessary since one such choice can realize each interval, and sufficient
since it bounds their maximum. The requirement is strict response < D.
If a[j] >= D then even an isolated instance fails. Otherwise each i<j needs

```
g >= ceil((sum(u[i:j]) + a[j] + 2J - (D-1)) / (j-i)).
```

For a finite list examine each interval. For a list of n jobs repeated
indefinitely, also require n*g >= sum(u). If this fails, work accumulates
without bound. If it holds, subtracting a whole period from an interval
of more than n predecessors can only increase or preserve the worst response.
It is enough to check one through n predecessors per end position with
cyclic indices. Include exactly n predecessors because different occurrences
of the same phase can have opposite jitter. An isolated phase uses no jitter
difference. The implementation returns the maximum of these requirements
and one binding reason, with zero-based indices. It uses quadratic time and
limits inputs to 2,048 rows. Any number of periods is covered only for the
specified repeated durations and arrival constraints.

Re-evaluate observed durations after a real deployment change. This model
does not estimate throughput for concurrent nodes, altered work, arbitrary
traces or an external network.
