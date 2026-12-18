# Streaming payment reobservation V43

This HIA coordinator implements the original public `reobserve_payment`
decision. Its distinct `GR43` frame and `trnm_g43_reobserve_step` entry preserve
the two original read snapshots and the owner's position between them. The
retained V32/V33 sources and V34 fold keep their existing identities.

## Original behavior

The first deferred SQLite transaction checks the actual schema and journal
identity, folds the complete journal and checks the existing recovery fence.
After that read transaction commits, HIA selects the original record and
requires its retained payment. It constructs the typed payment query from that
payment's source, subject, beneficiary and operation, together with the full
original obligation.

The original owner runs outside the first snapshot. HIA validates the returned
observation in the original order: context, anchor freshness, complete canonical
query binding and operation. It then opens a second deferred transaction,
replays the complete current journal, reapplies the existing recovery fence and
commits the snapshot. The sequence/root pair must still equal the first pair.
Success returns the complete original 321-byte payment observation.

The second pass validates state as well as the head. A malformed concurrent
append therefore retains its original replay error. A current recovery fence
can refuse an otherwise valid concurrent append before the final changed-head
check. Context, binding and owner errors retain their original position before
that second snapshot. A concurrent owner callback may commit through another
SQLite connection; those durable bytes survive a later refusal by this method.

This method has no event append, durable checkpoint update or committed-head
publication. The carrier retains the existing borrowed owner and connection
interfaces. It must keep the read-only method callable through `&self`, without
strengthening the original owner trait or replacing the owner's error identity.

## Private transport

The initial 260-byte frame carries magic `GR43`, operation 8, the existing
journal/configuration identity, record identity and 80-byte recovery fence.
The coordinate and fold-state buffers each have one MiB. The owner receives
the exact 137-byte query; its successful observation is 321 bytes. Final success
copies all 321 bytes, including fields that a caller might otherwise omit when
checking only the payment amount.

Both read snapshots use the existing mechanical SQLite protocol and unchanged
fold. The first and second sequence/root coordinates are separate. The stored
record, owner query and returned observation have disjoint retained regions.
The read-only result keeps durable commit status `NOT_ATTEMPTED`; successful
snapshot COMMIT commands do not imply a durable mutation by this coordinator.

## Actual native observations

The 70-function HIA source has SHA-256
`8e02f992e27d569126204d6a18bcd0c66b59dfc9f3e59ec6d69c8e70dcce226d`.
Its composed source has SHA-256
`9ca045b4227204fadffed4c5a2db7c6547948f246127338c5901b3c22d436546`;
the Core has SHA-256
`14c74b201a4ac0fb03146cdb64fb1ee204a472f72e409e41b61d110b9632865d`.

The complete producer qualification executes 64 cases and 24,426 machine calls
on each of Direct and pinned Selfhost E3. Their complete observation streams
agree. Raw-object, archive and executed-ELF readback pass, including inert
corrupted-byte refusal. The run binds 72 source inputs and 22 observer/readback
inputs before their relevant use and checks the complete execution interval.
Schema extraction includes the actual M12 source bytes in that binding.

Cases cover every returned query field, exact whole-obligation amounts, context
and stale-anchor precedence, missing and unrecorded payments, newer generations,
unchanged and stale recovery fences, owner failure before validation, concurrent
same-generation append, malformed appended records and the 181-record bank
crossing. Concurrent append fixtures use another real SQLite connection and
check every resulting journal row and metadata column. The first qualification
was interrupted by executor disconnection after one completed case; its partial
stream remains a separate unqualified observation.

`run_original.py` builds an independent caller of the genuine retained original
Rust public method. `compare_original.py` requires completed native and original
runs, strict original Clippy, captured actual caller/registry dependencies,
exact 64-case inventories and unchanged source intervals. It compares the full
321-byte return, typed failures, owner callback order and complete durable image.
The actual original a78f public-method run agrees on all 64 cases with both
native backends: ten successes, 51 typed invalid results and three owner errors.
It makes 54 owner calls and retains the twelve events actually appended by those
callbacks. The independent original compiler uses the original opt0/debug2
profile, checks 20 original source files and 63 actual artifact dep-info files,
and binds 60 actually compiled registry packages. Strict Clippy passes. Its new
caller and executed ELF have distinct identities; all protected prior target
artifacts remain unchanged across explicit cache reuse.

The comparison is recorded separately from producer native execution. Fifteen
admission controls refuse incomplete inventories, nonliteral flags, altered
compiler/profile identities and integer substitutes for Boolean fields. These
synthetic inputs do not represent execution.

The separate comparison input manifest requires every declared source and
observer input. Its 72/22 rosters are independently reconstructed from both
actual native build closures, the qualifier's initial inputs and its loaded
observer/readback modules. Extra inputs also require canonical relative paths,
exact byte identities and a complete comparison interval. Thirteen further
controls alter copies of actual retained streams, omit an actual schema input,
or mutate a copied source after stream readback; every alteration is refused.
The copied baseline still matches all 64 cases on both backends, and the actual
retained original/native files remain unchanged.

M12/Node integration and complete current consumer compositions remain separate
from this component result. Cross-target execution, original ignored funded
tests, performance acceptance, default activation and original Rust retirement
retain their independent gates.
