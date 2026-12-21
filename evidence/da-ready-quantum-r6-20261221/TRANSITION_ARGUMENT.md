# R6 transition argument and limits

This is a source-level argument for the proposed normal storage scheduling
change. It is not a machine-checked proof, cryptographic analysis, adversarial
execution, timing theorem or whole-project qualification.

## State and preserved transition

Let the current data-phase state include the ordered active peer vector,
each peer's incoming/outgoing cursor and optional original chunk, outstanding
request coordinates and original deadlines, missing/assigned digests, the shared
session, and the store. The R6 loop calls the byte-identical original
`ActivePeer::step` transition T_i on the current peer i. T_i includes its original
session checks and I/O debit sites; R6 supplies the same request-window value
and the same mutable session reference. No session or deadline is copied into
a new reservation.

At quantum entry the original assign operation has run at most once. The new
loop does not call assign. Induct on successful iterations k, 0 <= k <= Q:

1. At k = 0 the original staging bound and assignment rules hold.
2. T_i reads/writes the existing cursors and original staging buffer. Its request
   queue remains bounded by the same window. It makes no store call and does not
   allocate another chunk slot. Therefore the original per-peer chunk bound is
   unchanged after iteration k+1.
3. Existing outstanding requests retain the deadlines recorded when admitted.
   The unchanged T_i selects the earliest outstanding/choke deadline and calls
   the original checks. A newly admitted request receives the original policy's
   new-request deadline; this does not renew another request.
4. Actual I/O and frame admissions use the original debit sites. The same owner
   retains prior charges; an error neither subtracts them nor recreates a session.
5. The loop stops immediately after a false progress result or completed original
   chunk. An error propagates to the existing per-peer error handler. Progress
   from earlier successful calls is already ORed into the outer round variable.

This induction preserves those source-level invariants. It does not show
trace equivalence to Q1: calls to other peers, network arrival, checks, validation,
and store commits occur at different wall times. Which batch members are ready,
the cost incurred before an error, or whether an unchanged deadline is met may
change. Every such outcome must remain in the actual experiment.

## Validation and publication boundary

The completed buffer follows the same original binding-verification call and
session check before its digest is tagged ready. A tag contains no payload.
After all current peers have been visited, the existing ready-set helper borrows
the matching active buffers. Store input validation, permit, checkpoint,
transaction, FULL commit and postchecks are byte-identical.

Only a successful store return removes those chunks from missing/assigned and
credits downloaded bytes/chunks. Final successful fetch still requires the
original ordered complete readback and completed-fetch accounting. Thus the
success condition is unchanged even when transaction membership differs.
This statement relies on retaining the existing functional checks; it makes
no new claim about the strength of their cryptographic primitives.

As in R5, a storage error ends the explicit new API. Earlier commits remain.
The unchanged store can return an error after its commit, so no blanket rollback
claim follows. A re-entry must use the original verified-cache path and retains
the same spent owner. Counter diagnostics are per fetch invocation, not a new
quota: reporting zero calls on a warm-cache re-entry does not refund earlier
I/O or service-owner costs.

## Round fairness and counters

Admissions occur in the original setup stage before the data round. Let P be
the number of active peers at that boundary, with P <= 8. Each successful visit
advances the index. Removing the current peer leaves its successor at that index;
it never reintroduces an earlier peer. There are therefore at most P visits,
with at most Q step attempts each: C_round <= P Q <= 512 for Q64.

The service counter increments immediately before each attempted call. A
service-round counter increments only before that peer visit's first attempt;
assign failures without a step attempt do not create an invented service round.
For a successful aggregate report with exact counters, let R be service rounds,
C total attempts and L the largest actual visit. Each nonempty visit has between
1 and Q attempts, and at least one has L. Therefore

    R <= C <= R Q,  1 <= L <= Q,  L + R - 1 <= C <= L R.

For Q1, C = R and L = 1 whenever R > 0. For verified-cache-only completion,
C = R = L = 0. Checked cumulative counter overflow becomes sticky None and
diagnostic incomplete; it is never interpreted as zero. Failed operations do
not provide a successful aggregate report, and null output must not be treated
as absence of spent work.

These are service-call and accounting bounds. There is no bound here on setup,
allocation, validation, SQLite latency, scheduler delay or a syscall's wall time.
The original cooperative deadline checks remain the governing policy. No fixed
wall-time fairness or performance improvement is proved by Q's value.
