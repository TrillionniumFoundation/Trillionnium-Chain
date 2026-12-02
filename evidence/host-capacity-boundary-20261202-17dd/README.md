# Physical CPU capacity and the open four-second confirmation gate

This is a source and retained-observation review under the existing
[development plan](../../docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md).
It adds no scheduler, CPU credit, cgroup setting, deadline or runtime authority.
The original four-second, sixteen-worker confirmation target remains **OPEN**.
The published queue candidate reduces repeated channel attempts; it has not
qualified this service target.

## Exact evidence and reproduction

The original execution is Chain source
`477aa1c7964903dfd47d4effb2270b64f6f57884`, tree
`6c0201f1de7ee297ae078212fa526ed8674ba834`:

- [Run 46812428103, head protocol job 143225726513](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46812428103/job/143225726513).
- Artifact `15577467726`, SHA256
  `29cd4e31039292255993ffd589b910b2bc07eb753fbeb10d1b0e1eb75a1d5af1`.
- Original member `from-zero-native/confirmation/report.json`, SHA256
  `c4ae81920bd6d5daae8880c3da6772a85406a664e63b8c9e86ff7bcbc9349389`.

Given those original ZIP bytes, run the bounded reader:

```sh
python3 evidence/host-capacity-boundary-20261202-17dd/read_retained.py /path/to/original.zip
```

It hashes the ZIP and report, verifies original source/tree and selects complete
intervals. It reads JSON; it starts no Rust test, service, pressure client, CI job
or model. [OBSERVATION.json](OBSERVATION.json) retains its derived output.
[SOURCE_MAP.json](SOURCE_MAP.json) pins the reviewed source at both the original
execution and combined queue/toolchain head
`a02df0f4f9486403e3466a8ccf5e6bbd716d1c80`. Original measurements do not become
measurements of that new head.

## Necessary capacity conditions, with their assumptions

Let W=[t0,t0+D) be the original deadline window. Let K_parent(W) be a justified
upper envelope on CPU time the physical parent can supply during W. For a fixed
implementation and workload policy, let C_service be the CPU needed to complete
the target, C_other the CPU of other work that this policy cannot defer beyond
W, and C_overhead the remaining required accounting, scheduling and I/O CPU.
Count each actual CPU interval once. A necessary condition is

    C_service + C_other + C_overhead <= K_parent(W).

“Cannot defer” is a workload-policy obligation, not a claim that the operating
system cannot preempt a thread. An observed number of completed attack requests
is not automatically such an obligation. A correct bounded backpressure policy
may reduce that throughput while keeping all request classes under the same
rules. Any cancellation must still retain its existing permits, joining and
unknown-debt obligations until the real owner settles.

For impossibility from lower bounds, the required inference is

    L_service <= C_service, L_other <= C_other,
    L_service + L_other > K_parent(W)  =>  that fixed policy cannot finish.

An observed CPU duration on one execution is not a universal L_service for every
implementation, host or future schedule. Neither does a satisfied necessary
condition prove completion: late arrivals, sequential dependencies, earned
credit, socket waits, storage delays and scheduling may still miss the deadline.

The retained Host receipt records `cpu.max = 25000 100000`,
`cpu.max.burst = 0`, memory 2 GiB, swap zero and 256 tasks. Write Q=25 ms,
P=100 ms, and q=Q/P=0.25. The nominal capacity qD at D=4 seconds is 1 CPU-second.
In an **ideal hard-period model without carry**, a period-aligned window has
that bound. An arbitrarily aligned four-second window can intersect 41 periods,
giving the conservative envelope 41Q=1.025 CPU-seconds. This is a mathematical
envelope for that model, not a verified strict envelope of this Linux execution.

The [Linux CPU bandwidth documentation](https://docs.kernel.org/scheduler/sched-bwc.html)
describes allocation by quota periods and CPU-local runtime slices, including
nonexpiring slice remnants. Thus zero configured burst alone does not prove a
strict `q * elapsed` bound for every arbitrary short window. The
[cgroup v2 CPU documentation](https://docs.kernel.org/admin-guide/cgroup-v2.html#cpu)
defines a hierarchical maximum bandwidth; this setting does not itself reserve
a minimum amount of CPU for one application operation. The original report does
not retain quota-period phase, all CPU-local carry state or an independently
proved accounting-overshoot bound. Those quantities remain unknown here.

No system control was readjusted or probed to manufacture a smaller envelope.

## What the original intervals actually establish

The original baseline confirmed one transaction with six successors. Its client
confirmation latency was 2,804,827,578 ns. Under sixteen-worker pressure, the
receiver acknowledged all seven business submissions, but the independent
client confirmed zero of one before the unchanged 4,000,000,000 ns window.
The original `PUBLIC_REQUEST_DEADLINE` result is retained.

The receiver observer and traffic clock share a process-monotonic epoch. The
pressure offset is 84,755 ns. The reader selects only connections accepted after
that offset and closed before offset+D. For dispatched requests it additionally
checks actual worker return **and** task closure by that boundary: connection
closure alone would be insufficient if a cancelled worker were still running.
All selected dispatch CPU samples and frame I/O CPU samples are known; three
connections never started dispatch and have no dispatch sample.

| Disjoint measured interval set in the pressure window | Count | Recorded CPU, ns |
| --- | ---: | ---: |
| Attacker calling-thread request intervals | 476 | 246,750,000 |
| Receiver worker dispatch intervals | 520 dispatches in 523 closed connections | 265,249,287 |
| Receiver reactor frame I/O wrappers | Same 523 connections | 59,547,028 |
| Head client request intervals | 33 | 16,768,365 |
| Business Submit client request intervals | 7 | 3,587,808 |
| Sum of these intervals | | **591,902,488** |

These actor intervals are disjoint in CPU ownership or in time on the same
thread. Work, body decoding, signing and other nested dispatch phases are not
added again. Request names identify the original report rows; they are not a
proposed privilege or classification input for the service.

Two additional, disjoint original intervals fit entirely inside the window:
the two History client calls total 1,205,357 ns CPU, and the first independent
page uses 76,092,471 ns. The page's saved wall-end precedes its CPU-end sample
in the test source. The reader therefore uses the next same-thread History call
start at 2,300,040,999 ns as a later enclosing witness. The expanded known
within-window CPU subset is **669,200,316 ns**. It is a measured subtotal of this
trace, not a complete physical-parent measurement or a worst-case cost theorem.

The second page ends at 4,093,159,832 ns. Its entire 78,088,339 ns CPU sample
cannot be placed inside the four-second window; the reader excludes it from
that subtotal. Whole joined actor totals also include bookkeeping and possibly
post-window work, so they are retained separately and not used as strict
within-window costs.

### The 1.100 CPU-second calculation is explicitly conditional

The successful baseline's complete independent replay-and-confirmation interval
uses 507,944,299 ns CPU. The seven page intervals are nested within it and sum
to 501,230,918 ns; adding both would double count. Substitute that complete
baseline interval for the incomplete pressure replay while retaining the five
pressure interval sets in the table:

    591,902,488 + 507,944,299 = 1,099,846,787 ns.

This asks whether the same observed background completions and the same baseline
replay cost could coexist. It is **not** an impossibility result for another
schedule or implementation. It also omits unmeasured outer overhead and the
additional receiver History responses needed by a completed seven-page replay.
Backpressure may change the number and cost of background calls; implementation
changes may alter replay cost. The measured baseline is not an unavoidable lower
bound. The original Linux short-window capacity envelope has not been proved.

### Work and Host observations narrow the optimization question

| Pressure page | Owner Work CPU / wall, ns | Fresh Host checks in Work | Nested Host CPU, ns | Parent Work periods / throttled periods |
| --- | ---: | ---: | ---: | ---: |
| First | 65,497,015 / 793,859,312 | 1,099 | 62,234,111 | 8 / 8 |
| Second | 68,626,375 / 1,494,995,363 | 1,099 | 65,124,113 | 15 / 15 |

These are inclusive measurements, not additive actors. The Host observer
attributes CPU to invoking threads; the native phase clock covers its owner
thread. Their scope must be checked before interpreting a ratio. The first
page's initial cold-credit wait spans about 401 ms; its inner forty sleeps
request 80 ms and occupy 306,464,515 ns wall. Sleeps, Work wall time and whole
parent throttling are not CPU charges to add to the table.

Whole-parent `cpu.stat` deltas include other actors and diagnostic samples.
They cannot identify an individual owner's CPU, distinguish every filesystem
operation from scheduling delay, or prove a CPU minimum available to the replay.
The raw observer says its overhead remains in outer measured work. Some observer
and diagnostic bookkeeping lies outside the selected stamps. There is no
separate complete observer-cost number to subtract as though it were free.

## Where the existing control authority ends

| Actual source owner | Existing responsibility | What it does not establish |
| --- | --- | --- |
| [PublicServer and reactor](../../trillionnium/crates/trnm-pon-node/src/ingress/public_v3.rs) | Existing proof/read channels, two proof workers, one read worker, paid Task permits, original absolute deadlines | A physical CPU reservation for another Node or process |
| [ServiceMutationCpuDomain](../../trillionnium/crates/trnm-pon-node/src/ingress/public_v3/scalar_cpu.rs) | One shared logical epoch per cloned Arc; existing metering, two-operation limit, 100 ms start reserve, 250 ms CPU/sec refill | A host-wide capacity allocator across unrelated Arc accounts |
| [Node CPU binding](../../trillionnium/crates/trnm-pon-node/src/store/operator_continuous_owner.rs) | One Node-scoped domain, durable unclean-epoch checks; cold remote History starts with zero credit | A new free burst on another peer, page, signer or reopen |
| [KernelBudget](../../trillionnium/crates/trnm-pon-node/src/host_kernel_parent.rs) | Fresh physical parent, membership and five-limit verification at existing boundaries | Thread priority, minimum service share or a fair scheduler |
| [History owner](../../trillionnium/crates/trnm-pon-node/src/ingress/history_import.rs) | Exact paid continuation, fresh Host checks, original cancellation/deadline fences | Permission to sleep under a shared Node writer or bypass a late final fence |
| [Original test](../../trillionnium/crates/trnm-pon-node/tests/public_v3_from_zero.rs) | Separate receiver and independent verifier Nodes plus the unchanged sixteen client threads | Authorization to alter traffic identity, resource topology or workload to pass |

`signed_confirmation_phase_with_builder` opens receiver and verifier separately.
The server binds the receiver's domain, starting with its existing 2 CPU-second
logical balance. `remote_history_cpu_domain` creates the verifier's separate
cold account. The receiver ends near its full logical balance
(1,996,156,086 ns), despite physical throttling. Available logical credit is
therefore not a demonstrated physical backpressure signal in this trace.

Under the original test's inherited process/thread placement, the same parent
also contains the pressure client threads, which do not enter the receiver's
logical account. Passing a verifier the receiver's Arc would
change original cold-credit/debt semantics; it would still not meter all parent
activity. A host scheduling design would need an actual bounded registration
owner, cross-process/restart semantics, waits outside owner locks and a specified
fair policy. None is supplied by this evidence. No abstract scheduler is added
merely to label this gap closed.

## Queue and cancellation review at the published candidate

The exact generation/guard component already passed six real std channel/thread
controls. [QUEUE_COMPONENT_RECEIPT.json](QUEUE_COMPONENT_RECEIPT.json) preserves
that original receipt, including production source hash, compiler, commands,
outputs and timings. It explicitly says full Node and Task/reactor tests were
not executed. This review does not rerun them or promote component evidence.

The source review confirms these bounded ownership cases:

1. `Stage::Enqueue` checks the original task deadline, stop/cancellation flags
   and socket EOF/trailing input before consulting the retry hint on every pass.
   An unchanged generation keeps the same boxed Task and permits.
2. The generation is sampled before `try_send`. A Full result retains that
   sample. Every successful `recv` immediately publishes a Release increment
   and unparks the reactor, preserving a dequeue racing with Full retention.
3. Worker exit/unwind publishes the saturation sentinel and wakes the reactor.
   The sentinel permanently disables skipping, so the hint cannot suppress a
   real channel Disconnected outcome. Existing parent-held receiver Arcs and
   existing shutdown semantics remain; worker death alone is not channel closure.
4. A cancellation after enqueue is rechecked by the actual worker and native
   checkpoints. Shutdown explicitly joins all workers before dropping retained
   receivers and taking the final resource snapshot. Cancellation does not
   manufacture immediate permit release or assume a still-running call is done.

The remaining native Task/permit integration tests and full-source inspection
are still required on complete exact source. No new concrete cancellation defect
was established by this further static review. Queue retry counts, connection-ID
scan order and cooperative wakeup do not prove global fairness or a four-second
minimum CPU service curve. The original native service gate remains OPEN.
