# Cell BEP52 release member scheduling V1

Status: explicit candidate API with finite normal source-gate evidence. The
fixed same-input performance experiment passed its preregistered finite target. Production, model
quality, ordinary Hepta execution, independent custody and WAN qualification
retain their existing `HOLD_NO_GO` conditions.

## Purpose and caller boundary

The existing `fetch_member_parallel` overlaps peers inside one pinned member.
`CellBep52ReleaseSessionV2::fetch_members_scheduled` optionally overlaps several
independent members under that same complete-release owner. It accepts strictly
increasing member indices, the caller's approved endpoints and existing peer
policies, the same independently obtained plan commitment and loader context,
and an explicit `CellBep52ReleaseMemberScheduleV1`.

The local profile name is `cell-bep52-release-member-schedule-v1`. It changes no
wire format, content identity, signed domain, stored schema, release-selection
authority or execution permission. The API is available on Unix; its normal
source-work experiments are Linux-only because the original cooperative
calling-thread CPU profile is Linux-only. There is no new non-Unix fallback.

The public policy's internal limits are private. Construction and the internal
engine validate the original one-to-eight peer ceiling. A member's endpoint
count must fit both its existing peer policy and the global schedule. Member
indices must belong to the same immutable release plan. An empty selection is
a checked no-op, not a complete-release observation.

## One owner and global reservations

The engine borrows the original mutable transport session. It does not create
a second receiver reservation or worker thread. The operation identity,
absolute deadline, latched cancellation, peer refusals, connection attempts,
message attempts and actual socket byte counters continue across all members
and cold/warm continuation. Closing private buffers or sockets never refunds
transport or source-work charges.

Admission proceeds in caller order. An unfinished member holds its endpoint
slots until completion. A later member sharing an endpoint or any original
chunk digest waits. Shared-endpoint sources therefore retain their sequential
service order. A shared chunk becomes available to the later member only after
the earlier member verifies and publishes it to CAS and the later member runs
the original cache preparation again. This conservative rule can cause queue
head blocking; it is not general swarm or rarity scheduling.

The global private payload limit is checked before allocating the next original
`ChunkStaging` buffer. The existing binding determines the chunk size. Every
buffer is charged until verified publication or peer removal. The sum of these
buffers is bounded across all members, not multiplied by member concurrency.
The default-free experimental schedule uses two members, two endpoint slots,
one peer per member, window eight, and **four MiB in total** of such staging.

This counter excludes frame and metadata buffers, SQLite caches, and temporary
cache/complete-verification read buffers. It is not process RSS. Cache reads,
hashing, verification and SQLite operations still synchronously occupy the
shared thread; socket overlap does not imply fully nonblocking CPU/storage I/O,
hard preemption or a real-time completion guarantee.

## Integrity, completion and reports

Original setup, nonblocking cursors, issued-request coordinates, fixed request
and choke deadlines, chunk verification and CAS publication are reused. Each
member completes the original full ordered payload readback before exactly one
original completed-fetch charge. Every successful batch result contains one
report for each selected member; the internal cursor never re-admits a terminal
member. Idle polling checks the same deadline. Owned pending cursors and sockets
are released on every return.

The caller must still perform the original complete-version `verify_complete`.
Its separate attempt/byte/chunk reservations and later typed loader admission
are unchanged. Download or batch completion is not FinalUse authority.

Reports contain caller indices, completion order, original member fetch
counters, peak active members, reserved endpoint slots, active peers, aggregate
private staged payload and idle poll count. Per-member elapsed intervals overlap
and include preparation and final verification; they must not be summed as
batch wall time. Active-peer peak sampling occurs after setup and before any
peer removal in that service round. These peaks establish observed cursor/socket
overlap, not by themselves simultaneous useful payload delivery.

## Finite verification evidence on the earlier ROG source gate

The [retained observation](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8c5dd3949d89f84cdeeefcb26028b2bfd366c6dd/evidence/bep52-release-member-schedule-20261214-0edf/README.md)
pins c7 source, Rust 1.95, the unchanged Cargo lock and the actual formatted
implementation. The source gate compiled the release library test executable,
listed 991 tests, and executed exactly these three normal tests:

| Normal case | Observed boundary |
| --- | --- |
| Complete cache and empty batches | Two nine-member passes, 18 completed fetches, zero connections/wire/staging; original full-version readback |
| Shared endpoint with ordinary startup | Nine members complete in order, one active member, nine connections, 267 idle polls and matching wire bytes |
| Different endpoints with one shared chunk | One active member, one verified shared chunk reused, 16,420 bytes downloaded and complete six-member readback |

Each test passed independently with 990 others filtered out. Strict DA Clippy
with all targets and `-D warnings`, package formatting, preflight and the
183-package/26-workspace locked graph passed. This is not a full test-suite or
whole-repository gate result. The first source-gate attempt failed while
`sha2-asm` wrote to quota-exhausted `/tmp`; no new Rust test executed there.
That failure remains retained. The corrected run used its task-specific
temporary directory and preserved all protocol limits.

The actual formatted implementation manifest digest is
`6bd06da4afb8bb7e01fb17b9d9e43ab99ad0cca1410edda2b8d2829c9c2673f4`.
The formatter changed the experiment's historical byte prefix; the original
32,063-byte helper remains retained separately, and the executed source has its
own digest. A post-format evidence-label update changed one implementation hash
literal. Neither a lexical comparison nor finite testing is a universal
semantic-equivalence proof.

## Finite AB/BA observation and qualification boundary

The preregistered experiment executed six alternating AB/BA pairs, twelve
independent trials and twenty-four cold/warm phases. Both arms used the same
five-member, twenty-one-unique-chunk, 16,777,837-byte release with 16 MiB of F32
weights. Every phase read all 4,194,304 weights through the original admitted
tensor view and matched all 2,048 fixed binary64 outputs bit for bit. The two
sources held complementary complete-member sets (12 and 9 unique chunks), the
full fixture CAS was removed before serving, and each new receiver began empty.
This is a synthetic dense operator, not a real-model or partial-chunk swarm test.

The receiver retained its original absolute 30-second owner deadline, 5-second
request timeout, five lifetime connection reservations, 16,384 message cap,
64 MiB per wire direction, two full readbacks and 32 MiB retained-payload limit.
Source work and 10-second cooperative source-thread CPU limits were unchanged.
The same binary executed both arms. B used two members, two peers, window eight
and the same four-MiB total private staging cap. All six B cold phases observed
two active members/peers and 2,097,152 staged payload bytes; this fixture does not
saturate the four-MiB policy ceiling. All cold phases had 16,792,873 receive bytes
and 18,163 send bytes; all warm phases had zero transport after sources stopped.

The authorized fallback was Runtime host `desktop`, Rust 1.95 release, Intel
Xeon E5-2673 v3 at 2.40 GHz with 48 reported CPUs/affinity slots. This was not a
Colab or Kaggle run. CPU load and OS cache were uncontrolled; the one-minute
load average rose from 13.54 to 22.23. Release compilation took 276.46 seconds,
three normal component tests passed, and the single finite AB method completed
in 87.83 seconds under its original 180-second harness cap. No experiment budget
was enlarged and no additional AB pair was inserted after observing results.

| Pair | Order | A cold pipeline, s | B cold pipeline, s | Cold B/A | Warm B/A |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | AB | 3.134421 | 2.554682 | 0.815041 | 0.997204 |
| 2 | BA | 3.133819 | 2.426450 | 0.774279 | 1.058274 |
| 3 | AB | 3.348472 | 2.645008 | 0.789915 | 0.950652 |
| 4 | BA | 3.272806 | 2.647879 | 0.809055 | 1.041337 |
| 5 | AB | 3.239611 | 2.890877 | 0.892353 | 1.019020 |
| 6 | BA | 3.294002 | 2.549871 | 0.774095 | 0.948556 |

All twelve trials and twenty-four phases passed correctness with no missing
trial. The frozen independent reader passed 404/404 checks; re-running that
reader locally against the returned native stdout reproduced the entire JSON
summary byte for byte. The median of the six paired cold B/A ratios was
0.7994847602, with all six cold pairs faster; the paired warm median was
1.0081121395. These meet the original thresholds (cold median at most 0.90,
at least five cold improvements, warm median at most 1.10). Warm regressions in
pairs 2, 4 and 5 remain visible above. The result is not a significance test or
a claim of general speedup under controlled host load.

Raw result SHA256 is
`4533a021fb4ba9f0e40946ae6116bccc87668c00ad4a69d860c3663ba6d2e97f`;
raw native stdout SHA256 is
`14227ea640817ca05f82a9b8ac7e8d2cd5edddccf63997d7a3543e99a19f5e10`.
The [retained observation](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8c5dd3949d89f84cdeeefcb26028b2bfd366c6dd/evidence/bep52-release-member-schedule-20261214-0edf/README.md)
provides the complete fourteen-file artifact archive, individual pair results,
source/binary interval checks and earlier unsuccessful preparation attempts.

## Retained preparation failures and limited source scope

The original desktop checkout timed out before native execution. The later
unknown upload/start was reconciled under its original key: the runner was
absent and the process exited before any native trial. The next exact worker
reached the locked Cargo graph but timed out waiting on its online index; this
also produced zero native trials. A separate local-clone preparation then failed
on absent promisor objects. None of these observations was removed or counted
as a successful trial.

The final source-only correction used an independent genuine Git worktree and
index sharing the same task-owned c7 object store. It materialized and verified
only the original 2,518-file, 44,105,321-byte input inventory, each file's SHA256,
Git blob and mode. It did not claim that all 46,080 repository paths had been
materialized or tested. The original source bytes remained unchanged. A separate
Cargo home contained only the 162 checksum-verified public crate archives and
necessary public index data; Cargo then resolved the unchanged 183/26 graph
offline. This did not copy provider credentials or imply OS-level isolation.

The original Colab request actually reached planning and allocation review but
was rejected `COLAB_RUNTIME_NOT_TASK_OWNED`, with zero provider dispatches and
no adoption or cleanup of the external runtime. The original Kaggle evaluation
reported three accounts not ready (one HTTP_ERROR, two AUTH_INVALID); no Kaggle
experiment was dispatched. All cloud refusals remain separate from local data.

## Interpretation and remaining work

The original adapter checks the current immutable context once per member;
the new adapter checks it at batch entry and exit. Fetch checks are five versus
two, while both retain two more checks around the original full-version readback.
The measured difference therefore belongs to the complete adapter, including
network scheduling and repeated-context costs. Warm CAS reads also differ from
cold; warm time is not a measured Amdahl serial fraction.

The invariant discussion is source-level reasoning plus the finite normal
controls. It is not a complete adversarial proof or a guarantee of termination
beyond the existing cooperative deadline contract. Sync cache/hash and complete
readback still occupy the shared receiver thread, and the receiver has no new
aggregate read/hash/CPU credit account. Four MiB is private unverified payload,
not RSS. Model data availability, independent failure domains, WAN throughput,
ordinary Hepta FinalUse and model learning quality retain their open conditions.

The eleven implementation/test files remained identical during this observation.
Later documentation, generated inventory and current-correspondence updates
require their own exact candidate gates; this benchmark does not qualify those
changes, all other tests, other branches, the full repository, PoN or PQ.
The API remains explicit and optional with no default activation.


## Retained source and historical qualification

This method document retains the original bounded research scope from
`8c5dd3949d89f84cdeeefcb26028b2bfd366c6dd`. The maintained ordinary source still contains its
explicit storage API or example owner, with separately reviewed current
source and functional gates. Any quoted original performance, resource or
host observation remains tied to its original source, binary, inputs, and
host; it is not newly executed, inherited as a current qualification,
or promoted to production authority. The original raw observations are
retained only through their historical source identity.
