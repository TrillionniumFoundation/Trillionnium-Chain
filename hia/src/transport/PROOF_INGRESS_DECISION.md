# Typed proof-work ingress decision

The private `proof_ingress_decision.hepta` kernel ports the bounded
decision rule of the
[retained transport proof ingress](../../../trillionnium/crates/trnm-transport/src/proof_admission.rs).
It takes an immutable held-permit roster and computes the decision in HIA.
The original owner checks Stopped, then duplicate digest in the requested lane,
then that lane's global limit, then the public per-peer limit. The recovery
slot is distinct even for the exact same digest. An already-cancelled permit
still occupies capacity until it is dropped.

A successful check does not mint a permit, reserve capacity, choose a lane
from remote bytes, grant recovery capability, or run any work. Only the
holding owner can supply a synchronized snapshot and combine this check with
its mutation in one critical section. Mutex poisoning, stop/resume transition
and generation fencing, permit cancellation/lifetimes, and production Node
integration remain with the retained owner. Never invoke this as a remote
command or as an alternative ingress route.

## Local borrowed ABI

`f0(readbuf input, mutbuf output, mutbuf scratch) -> u32`. Output and scratch
are untouched and may be empty. The input is immutable.

| Offset | Width | Field |
| --- | ---: | --- |
| 0 | 8 | ASCII `TPID0001` |
| 8 | 1 | Owner-selected lane: 0 public, 1 recovery |
| 9 | 1 | Stopped flag: 0 or 1 |
| 10 | 6 | Zero reserved bytes |
| 16 | 32 | Candidate peer identity; zero on recovery |
| 48 | 32 | Candidate proof digest |
| 80 | 0–260 | Exact 65-byte rows: lane, peer identity, digest |

The roster has at most three public rows and one recovery row. Recovery
uses the original all-zero peer. No same-lane digest occurs twice and no
public peer appears more than twice. The kernel rejects inconsistent rosters
rather than deriving a verdict from impossible source state. Rosters need no
ordering and contain actual held permits, not only the permits still
eligible to execute. This private ABI changes no network or stored format.

| Status | Meaning |
| --- | --- |
| 0 | Predicate passed; no permit issued |
| 1 | Malformed private frame |
| 2 | Inconsistent held-permit roster |
| 16 | Original `GlobalBusy` |
| 17 | Original `PeerBusy` |
| 18 | Original `Duplicate` |
| 19 | Original `Stopped` |

Qualification compiles the unchanged original Rust module and runs all six
of its retained tests. The differential adapter holds actual original
permits, stops the owner, and either keeps it stopped or resumes without
dropping those permits. The resulting original acquisition refusal or
success is compared against each pinned HIA native machine backend, with
additional private framing and immutable-buffer controls.
