# Current ordinary Worker native profiles

This additive publication rebuilds TaskLock, Ack append, Log append with the same
Ack owner, and ingress update against one explicit current source checkpoint.
Original production modules and all historical native publication files remain
unchanged. The current adapters use native/current_profiles_v1; public environment
selectors and their existing Cargo feature requirements retain their meanings.

Run the project preflight before edits/builds. Run the producer outside the source
tree with the pinned toolchain and compiler. It executes the actual original
native builders and their original static consumers, retains the original source
domain as an exact subset of the current complete domain, and requires rebuilt
archive bytes to equal retained products. A binding refresh cannot silently
introduce a changed machine product.

The Log producer consumes a fresh current Ack package and verifies all four
static Ack consumers, exact source metadata, typed projection, native archive,
linker layout and shared original owner/reader bytes. It does not modify or
weaken the old Log producer's frozen Ack pin. Complete ordinary Worker tests and
final executable inspection are separate required qualification stages.

Final inputs must share a reviewed common checkpoint after the intended Node
registry/workspace changes. Source edits after generation invalidate these
bindings. Do not modify or add files here after qualification without regenerating
the affected publications and repeating the required gates.

No private-only profile is advertised as ordinary Worker support. Whole Worker,
whole chain, production activation and retirement remain unaccepted.
