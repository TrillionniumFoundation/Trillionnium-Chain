# Two declared versions on three partial stores

The [integration fixture](resident_warm_v1.rs) joins native TCM1, TCD1,
TMR1, TCV1, bounded TCP, cache readback, RAM admission and a local
numeric consumer. It replays the [fitted CPU trials](../README.md).
This is an experiment on one nonroot Linux machine. No live operator,
WAN, real model, protected receiver, autonomous selection, GPU, settlement,
consensus or production authority is exercised.

## Procedure

For each of the 32 paired tasks, pin a parent and one candidate independently
of peer replies. Each version binds a 64-chunk base, one adapter slot,
two numeric environment files, dependencies and layout. These files
describe a toy operation. They do not inventory a deployable executable.
The candidate's direct parent root must verify against the parent.
The original packing database is closed and removed before transfer.

All three partial stores have the manifests. Each payload chunk is assigned
to just one store in round-robin order. All three providers, taken one at
a time, fail complete readback of both versions. Use a fresh receiver per
case. Fetch the parent, then the candidate with that same receiver.
Both operations share a 30-second outer deadline. Each has a ten-second
limit and a 512-connection cap. Server and receiver counts must match.
All providers shut down before their directories are removed. The receiver
reopens read-only, rechecks both versions and prepares three closures in
RAM. Its cache is closed and removed before the linear operation.

The two versions share 64 base blocks and the same two environment
objects. Each has its own adapter. The RAM accounting therefore has
68 unique chunks, 1,081,417 unique payload bytes and 132 references.
Each task working set has 67 references. The test evaluates the parent,
the candidate and the version requested by the frozen local decision.
It requires the expected output and rejects a mismatched task, the other
version's context and a cancelled admission. No executable is loaded from
a provider. The [numeric check](resident_inputs.py) consumes the first
held-out row for each seed and uses NumPy x(W + AB) in binary64.
The Rust consumer reads the FP32 arrays from RAM and uses binary64 scalar
accumulation in xW + (xA)B. The tolerance is 1e−10 absolute per component.

## Measurements on the original Rust tree

The [capture](resident2.jsonl) contains 32 cases per profile at source
`6cbb57f21b32488b17cf3eb191c6f35e3940e5bd`. The first local draft
failed to compile because it omitted the SocketAddr import. The corrected
release fixture completed all 128 cases and passed strict Clippy.
Ordering rotates by case. The same 16 positive and 16 negative decisions
occur under each profile. These are 32 distinct candidate weights.
Maximum absolute output difference was 2.665e−15. Every cold fetch used
all three providers. Every update fetched exactly 16,384 payload bytes,
with 66 chunk positions already present.

Medians over 32 runs per row include native acquisition and verification.
Response bytes omit request frames and TCP/IP overhead. Rejections count
unsuccessful replies from stores missing a requested item. They are
included in the operation's limits and counters.

| Phase | Profile | Connections | Requests | Rejected | Response bytes | ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Cold | Ordered V1 | 76 | 76 | 5 | 1,069,053 | 11.826 |
| Cold | Rarest first V1 | 83 | 83 | 0 | 1,069,149 | 12.456 |
| Cold | Persistent V2 | 6 | 76 | 5 | 1,069,053 | 1,046.143 |
| Cold | Persistent rarest first V3 | 3 | 83 | 0 | 1,069,149 | 1,294.992 |
| Update | Ordered V1 | 5 | 5 | 2 | 19,231 | 4.977 |
| Update | Rarest first V1 | 6 | 6 | 0 | 19,243 | 5.045 |
| Update | Persistent V2 | 3 | 5 | 2 | 19,231 | 46.646 |
| Update | Persistent rarest first V3 | 3 | 6 | 0 | 19,243 | 129.293 |

The persistent paths use fewer connections and exhibit much longer elapsed
times on this host. More availability requests avoided missing-item replies
in these trials. These results depend on local scheduling, the TCP stack
and the fixed placement pattern. Each block has only one copy. A provider
loss can prevent cold completion. The three stores cannot qualify the
independent replica duty.

Run `python3 -B summarize.py` and `python3 -OB test_resident.py` in
this directory for the [reader](summarize.py) and [tests](test_resident.py).
Use `bash scripts/experiments/adapter_layout_v1/resident/run.sh` from a
clean nonroot Linux checkout with Rust 1.95.0, Python 3 and NumPy 2.3.5
for a [fresh build](run.sh). The experiment does not edit the native tree.

## Matched socket comparison

The provider writes a small header and a body separately. On a persistent
connection it services one request at a time. This makes the interaction
of Nagle buffering and delayed acknowledgments a possible explanation
for the long waits. The [pilot](sc1.jsonl) repeated the 128 trials with
TCP_NODELAY on accepted persistent streams. The cold medians for V2 and
V3 fell to 7.964 and 8.343 ms. This comparison has a time-order confound.

The [paired trial](paired.jsonl) uses native sources from
`2234ade8f06a1137d6af6e7578545a71c17f74a9`. The [builder](crossover.py)
pins both versions of the provider and the untouched workload, selects
one row at a time and builds two distinct release binaries. Each candidate
uses both arms, one process per arm. Original runs first on indices 0 and
3 modulo 4. TCP_NODELAY runs first on the other 16 candidates. Profiles
rotate identically in each pair. The design balances order but does not
randomize machine load or separate candidate identity from order.

| Profile | Phase | Original µs | NODELAY µs | Median paired ratio | Faster / 32 |
| --- | --- | ---: | ---: | ---: | ---: |
| Ordered V1 | Cold | 9,255 | 8,990 | 1.045 | 18 |
| Rarest V1 | Cold | 9,381 | 9,161 | 1.026 | 20 |
| Persistent V2 | Cold | 1,043,182.5 | 6,764.5 | 153.927 | 32 |
| Persistent rarest V3 | Cold | 1,289,792 | 7,534 | 170.407 | 32 |
| Ordered V1 | Update | 3,758.5 | 3,746 | 1.019 | 19 |
| Rarest V1 | Update | 3,766.5 | 3,743.5 | 1.009 | 17 |
| Persistent V2 | Update | 45,601.5 | 3,571 | 12.745 | 32 |
| Persistent rarest V3 | Update | 128,457.5 | 3,765.5 | 34.360 | 32 |

All 128 pairs agree in every recorded field except time. This includes
response bytes, rejections, decisions, commitments and numerical error.
Median original / changed cold time in the two order groups was 154.6
and 152.9 for V2, 166.9 and 176.5 for V3. Neither short-connection
control shows an effect of that size. The table reports latency medians
and the median of ratios computed per pair. It gives no network throughput
multiplier. The result applies to this machine and this serialized loopback
workload. No packet traces or kernel timers establish an ACK mechanism.
Sending more small packets can cost bandwidth. A wide-area trial should
measure on-wire bytes, queue depth, concurrency, loss and tail latency.

Run `python3 -OB test_socket.py` for the [checks](test_socket.py) and
`python3 -B socket_results.py` for the [paired analysis](socket_results.py).
A [fresh comparison](crossover.sh) uses the same prerequisites as the
single-arm experiment. Invoke it from the repository root with
`bash scripts/experiments/adapter_layout_v1/resident/crossover.sh`.
The reader checks fresh pair integrity without requiring any speedup.

## Rebuilding both comparison arms

A [second capture](fresh13.jsonl) was produced end to end by the clean
comparison script at `d054fabd4c37fea9b3c47a66144fb6b6fcec627b`.
The source checkout, Cargo target, input generation and processes were
fresh. The machine, assignments, provider placement and 32 candidates
were reused. No non-time observation changed across builds or arms.

| Rebuild profile | Original cold µs | Changed cold µs | Original update µs | Changed update µs |
| --- | ---: | ---: | ---: | ---: |
| Ordered V1 | 11,414.5 | 11,538.5 | 4,641.5 | 4,974.5 |
| Rarest V1 | 12,350.5 | 13,217.5 | 4,854.5 | 5,036 |
| Persistent V2 | 1,043,675.5 | 8,440.5 | 46,417 | 4,503.5 |
| Persistent rarest V3 | 1,292,114 | 8,822.5 | 129,188 | 4,557.5 |

The two V1 controls drift in the opposite direction from the first run.
As a sensitivity check, divide each persistent original / changed time
ratio by that of the corresponding V1 policy in the same candidate and
phase. If elapsed time is multiplied by an arm-specific factor common
to both policies, that factor cancels. Interference specific to one
policy can remain. The [analysis](compare_builds.py) does this before
taking medians. No timing result is used to accept a fresh build.

| Adjusted ratio | Initial median | Rebuild median | Minimum across both |
| --- | ---: | ---: | ---: |
| Cold V2 | 146.74 | 125.90 | 65.23 |
| Cold V3 | 171.66 | 151.01 | 88.72 |
| Update V2 | 12.41 | 10.75 | 7.67 |
| Update V3 | 34.13 | 28.24 | 19.46 |

These are descriptive statistics from one host. Counting the rows from
both builds as 64 independently trained candidates would double the
sample size incorrectly. Run `python3 -OB compare_builds.py` and
`python3 -OB test_compare_builds.py` for the [checks](test_compare_builds.py).
