# R6 fixed nonblocking service quantum: design and proof obligations

## Evidence boundary and hypothesis

R5 remains frozen. Both ready-batch invocations published 240 downloaded chunks
in 240 successful singleton batches across 48 parallel observations. The paired
primary goodput geometric ratio was 0.9204362894510497, with order reversal.
That evidence does not establish a throughput benefit or the unique reason why
no ready set had more than one member.

R6 tests one fixed hypothesis: bounded extra calls to the existing nonblocking
peer step may allow data already queued at multiple peers to complete within
the same existing poll round. The only candidates are Q = 1 and Q = 64. Q is
the maximum number of **step calls**, not messages, frames, blocks or chunks.
There is no tuning campaign or guarantee that a batch will contain two chunks.

## Source contract

`src/cell/bep52_storage/peer/parallel.rs::ActivePeer::step` preserves original
request and choke deadlines, fills the existing outgoing request window, and
calls at most one front outgoing cursor step and one incoming cursor step.
`src/cell/bep52_peer/nonblocking.rs` performs bounded nonblocking socket calls.
A nonempty frame header returns before its body; partial headers, partial bodies
and partial writes retain the existing cursor and actual byte charges. Therefore
one ActivePeer step is not one completed incoming frame. WouldBlock/Interrupted
are existing no-progress outcomes. Every existing deadline, frame, byte,
coordinate and owner check remains at its original call site.

`ChunkStaging` retains one original buffer per active peer, at most 4 MiB each.
Outstanding requests retain their initial absolute deadlines. Servicing another
step does not renew them. The request window remains 64 in the fixed observer,
and remains caller supplied in the library; Q does not change that window.

## API and minimal implementation

A new explicit `CellBep52StorageServiceQuantumV1` has only `SingleStep` and
`UpTo64Steps`. A new ready-quantum fetch API returns the existing ready-batch
report nested alongside Q and service counters. Its two enum arms instantiate
the same implementation and observation logic with fixed Q = 1 or Q = 64.
The original per-chunk API and R5 ready-batch API remain Q = 1 and do not collect
the new service counters. Their public report types and error paths stay intact.

The per-peer body assigns at most once, then calls the original step at most Q
times. Each successful call immediately updates the original round-progress
variable. A false progress result, completed original chunk, or original error
stops service immediately. An error after earlier progress must not erase that
progress. Validation occurs at the unchanged completed-chunk boundary. The
original all-peer round ends before the existing ready-set batch is committed.
No new thread, payload queue, payload copy, extra staging, wait-to-fill, or
additional chunk assignment is introduced. The original 1 ms sleep occurs only
when the whole existing round has no progress.

Eight source paths change: three existing export modules, `peer/parallel.rs`,
the existing `peer/tests/window.rs` module declaration, a new normal-input test
module below that directory, and the observer main/selection sources. Store,
cache WAL, peer cursors, session, staging, setup, source owner, delay proxy and
request-window implementations remain byte-identical. The sole plan is appended.

## Boundedness, fairness and accounting obligations

For any serviced peer-round, 1 <= calls <= Q. There are at most P <= 8 active
peers. Removing a peer keeps the current index; it cannot cause an already
serviced peer to run again, and new admissions occur at the existing round start.
Thus at most P*Q <= 512 ActivePeer step calls occur in one round. An earlier peer
cannot retain control indefinitely by continuously producing data: after Q calls
or an early stop, the next retained peer gets its turn. Completed chunks stop
the quantum before validation/publication, and no second chunk is assigned in it.

This is a service-call fairness bound, not a fixed wall-time guarantee. Assignment,
validation, setup, SQLite, the OS scheduler and original nonblocking syscalls can
consume time; deadline checking is cooperative. No hard real-time or WAN claim
follows. Q64 can change scheduling and CPU cost, including adversely.

New diagnostics count attempted step calls before entry, including an attempt
which returns an error. They count a peer service round only when its first step
is attempted and record the actual maximum within any such round. Checked total
counter overflow is sticky None/incomplete, never a valid zero and never a new
failure in old APIs. These counters cover only data-phase ActivePeer steps,
excluding setup advance and the blocking control-window path.

Every actual protocol operation still debits the same unrefunded owner. No elapsed
time or cost is removed. For N successfully published distinct chunks, P active
capacity, and K successful store calls, N <= P*K and K <= N; largest batch <= P.
Warm verified-cache completion has N = K = calls = service rounds = 0.

## Storage and error semantics

R5 semantics remain: only already complete, binding-verified buffers participate
in the existing store batch. Every member is fully revalidated by the store.
The original shared writer permit, zero-WAL checkpoint, BEGIN IMMEDIATE, FULL
commit, postchecks and final ordered payload readback remain. Success credits
are issued only after the batch store call succeeds. A storage error ends the
new API; earlier successful commits remain. A commit/postcommit error does not
prove absence of writes. No all-Err-is-rollback claim is made. This work does not
qualify power-loss durability.

The old nine-part publication bank observes single-chunk publication, not the
ready-batch call. The new observer schema rejects combination with old phase
flags. This does not prohibit generic collector use in the library.

## Validation and one comparison

Necessary tests cover normal one/two-peer complete bytes and cold reopen, the
same owner on warm re-entry, original legitimate choke/unchoke and reversed valid
responses, ordinary valid-input cache-capacity refusal, counter overflow as
incomplete, selector scheduling, and retained R5/old positive paths. Default and
feature builds, strict Clippy, formatting, locked graph and source identity are
separate gates; none certifies the full project or model efficacy.

After review and freezing, preregister one complete A1/B1/B2/A2 comparison using
the same binary and diagnostics: A = Q1, B = Q64. Every invocation retains the
original matched matrix of 36 observations / 42 rows, all owner lifetimes, 10 ms
one-way injection, 10 s metered-owner CPU, 500 s payload deadline and 5 s request
timeout. Use the existing own ext4 TMPDIR method and prove actual source and
destination locations. All failures and all twelve conditions remain. No subset
stands in for the full matrix; no repeat or changed Q follows merely to improve
the result. New service/batch counts and original source-owner final states are
recomputed from raw output before any performance claim. Instrumentation and
whole-process I/O limitations remain explicit.

Status at this design boundary: source contracts read; new implementation,
native functional evidence and comparison still pending.
