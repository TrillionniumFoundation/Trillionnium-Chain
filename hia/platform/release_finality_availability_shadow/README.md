# Ordered availability-prefix refusal witness

The locked Rust public verifier fully processes availability before starting
commit. The existing raw two-phase preparer must project both before either
signature check, so malformed but canonical commit can hide a true earlier
availability Signature refusal. This qualification fixes that isolated
observation, not the full ordered verifier.

One private ELF call takes the unchanged raw RLFR0001 frame. It owns a single
immutable copy and invokes three real hidden HIA objects in order: the
conservative raw-load witness, native semantic prefix plus availability-only
projection, then native strict verification of the fixed availability phase.
The mechanical C bridge performs bounded extent and capsule handoff checks
and forwards genuine statuses. No host verdict, transcribed projection,
caller-supplied phase, or permission leaves this artifact. Its mutbuf is
untouched. Sparse ELF exports/imports and byte-identical native text before
and after symbol binding are checked. The checked linked image runs in an
independent process for each pinned backend.

Status 19 is the proven original availability Signature refusal for the
supported subset. Status 0 means only that availability passed, regardless
of commit; it does not mean certificate validity. When the earlier raw-load
witness refuses or returns Unknown, later phases are not entered. Projection,
ambiguous scope, binding or different native availability refusal returns
Unknown rather than a made-up public Rust error. The raw envelope is limited
to 1 MiB here; the span splitter still needs top-level certificate objects
and structural brackets, including the commit span. Thus a canonical
non-object commit can still hide an earlier signature refusal from this
witness (Unknown, not overwritten by a commit-specific error). There is no
full nested error taxonomy, no production route or release authority.

The focused test compares both linked images with the actual locked public
Rust reader and proves the existing two-phase preparation cannot emit a
candidate on the same two compound controls. It also covers an earlier
Canonical refusal, a shape failure, good availability plus corrupt commit,
and conservative Unknown with a non-object commit.

The C bridge retains explicit fortification and stack protection and uses the
[narrow finality C runtime profile](../release_finality_shadow/README.md#checked-c-runtime-profile).
Only the compiler's two checked-memory/fatal libc imports are added. All
original HIA phase-symbol, machine-text, loader and public-export checks remain.
