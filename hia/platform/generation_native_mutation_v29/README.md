# Native persistent generation mutation V29

V29 composes the HIA generation mutation coordinator with a held SQLite prepare,
physical checkpoint rereads, cached native signing and the owned Linux Witness
transport. Its public constructor accepts a signing owner and a caller-owned
Unix descriptor. The same native image performs monotonic-clock, entropy and
transport operations. The descriptor layout and ownership rules are in [api.h](api.h).

## Persistence and authentication

Opening an owner physically reads the complete SQLite journal before querying
the authenticated Witness checkpoint. Preparing a new record or replaying an
existing record follows the retained coordinator ordering:

1. Read the actual complete journal and authenticate its current checkpoint.
2. Hold the V21 `BEGIN IMMEDIATE` fence while the genuine Node runtime provides
   clock, funding and claim inputs to the HIA prepare operation.
3. Reread the actual journal even when the action reports failure. Compare the
   resulting checkpoint with the committed HIA result and apply quarantine rules.
4. For a one-record successor, authenticate `Advance`, then physically reread
   the final checkpoint before publishing the result. A replay preserves the
   journal and returns the current invocation head without a redundant advance.

The GC18, GP12 and Witness wire formats retain their original meanings and the
original 250 ms operation deadline. The coordinator and mutation emitter are
the exact earlier candidate program bytes identified by [reused-source.json](reused-source.json).
Reusing those source bytes does not recover the earlier candidate's execution
archive. V29 obtains its own observations from newly built images.

## Native composition

Each backend links 33 native objects and three provider objects. Seven retained
V20 objects implement generation ownership and physical journal reads. Thirteen
V27 objects provide cached signing, typed transport and direct Linux I/O. Eight
V21 objects implement the held prepare. Two HIA units and three emitted calling
layers provide the mutation coordinator, final checkpoint reads and the new
constructor. The existing SQLite provider remains a separately checked dependency.

Only reviewed symbol names are rebound in the retained calling layers; their
complete instruction bytes stay unchanged. The 32-byte public constructor
descriptor contains the signer, an `i32` descriptor, a zero reserved field and
an optional audit sink. A private native bridge inserts fixed local transport
entry points into the retained internal descriptor. Callers supply no physical
callback functions. The provider owns one CLOEXEC duplicate, while the original
descriptor remains the caller's responsibility.

## Qualification

The [qualification driver](qualify.py) freshly builds selfhost and direct images
and the unchanged original Node libraries in separate private output trees.
It generates common inputs, runs both native ordinary matrices, six native error
cases per backend and four native factory ownership cases per backend. Only then
does it run the independent original ordinary and error processes, followed by
their inspections of candidate databases. The retained command sequence has
exactly 20 entries, including fresh builds and input generation.

The six ordinary cases include two new successors, two hot retries and two cold
reopen retries. The observer retains complete binary journals, nine complete
record-body fields, real Node callbacks, typed native audit pairs, independent
Unix peer transcripts, descriptor identity and flag observations, and peer EOF.
The original's separate pre-stop `Current` observation remains in its census.
Separate observations of the real clock are compared at their documented byte
positions; the remaining event bytes must match the original completely.

Factory controls exercise reserved-field rejection, a negative descriptor
rejected with `EINVAL`, a closed nonnegative descriptor rejected with `EBADF`,
and an invalid GC18 after resource adoption. The first three retain the live signer. The
fourth consumes it under the retained constructor contract and releases the
native descriptor duplicate. The observer only queries still-live owners.

The six error cases use real SQLite state, a separate Unix Witness peer and the
ordinary Node runtime. The [error reader](error_observations.py) independently
checks raw status words, checkpoint and complete journal bytes, nine public
record fields, native audit pairs, Node calls and descriptor lifecycles.

| Observed case | Required state transition |
| --- | --- |
| Constructor checkpoint mismatch | Return 111 with no live owner; release the adopted duplicate. |
| Current response EOF | Return 110 and quarantine before Node mutation; a repeated call returns 109 without I/O. |
| Node clock callback failure | Return 110 without quarantine or append; restoring the clock permits the same identity to succeed. |
| Transaction head changes after Current | A real second SQLite writer commits cancellation; the held writer fence returns 121 before Node preparation and preserves the external record. |
| Advance disconnect before Witness commit | Preserve the appended local record and old remote head, return 110 with quarantine, and refuse a cold checkpoint mismatch. |
| Advance acknowledgment lost after Witness commit | Preserve matching advanced heads, return 110 with quarantine, then authenticate Current through a new owner and replay without another claim or append. |

Both Advance failures preserve the uncertain-CAS observation. The qualified
cases retain the original 250 ms budget and no host physical callbacks. A failed
error process retains its process and terminal-read failures before allowed
independent inspections are attempted. The Rust partial-history inspection is
available when the root result is absent; it records existing retained pairs
with zero native calls and no qualification claim. A present root result that
cannot be parsed or does not meet the complete inspection contract remains a
failure and does not enter that missing-result branch. These retained failures
cannot satisfy the positive inspection status.

The [independent reader](readback.py) checks actual compiler input and object
identities, complete linked text and relocation targets, source capsules,
unmodified original libraries, complete process order, raw observations and
resource lifecycles. It makes no native calls. The CI runner also requires
altered scope, source, object, original-build, factory, error and compiler-provenance
receipts to be rejected without modifying the original observations.

## Acceptance boundary

An emitted image alone has status `NATIVE_MUTATION_EMITTED_NOT_EXECUTED`.
`NATIVE_MUTATION_DOMAIN_PASS` requires both backends, all six ordinary scenarios,
the four factory ownership cases, the six observed error cases, genuine original
comparisons, complete physical inspections and unchanged source intervals. Exact-commit CI separately binds these observations to the
triggering Git revision.

This domain leaves complete fault and race coverage, general crash/rollback/CAS
recovery, the complete production Node transaction, cross-target operation,
deadline performance, original-package retirement and whole-chain activation
as separate acceptance gates. The source fragments therefore keep
`node_integration_complete` and `retirement_accepted` false.
