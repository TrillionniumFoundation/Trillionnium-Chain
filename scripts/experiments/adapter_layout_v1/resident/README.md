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
