# Private cold-adoption replay evidence check

The retained SQLite original orders decisions by revision. After decoding the
same held row and finding its candidate, it compares the row's persisted
evidence bytes against that candidate's typed observation set, before choosing
the historical action or reconstructing the receipt.

This bounded, read-only HIA kernel mirrors that original evidence predicate.
Its private RAE1 loan contains the literal magic, a little-endian u16 original
evidence byte count, a u8 retained count, a reserved zero byte, the unmodified
persisted evidence byte span, then the exact original candidate's sorted 64-byte
observation IDs. The retained side allows 0–16 IDs and must be sorted and
unique. The persisted span allows up to 1088 bytes to represent the original
16-word count rejection; accepted rows contain 1–16 complete 64-byte IDs.
The scan advances only through the two checked extents; each accepted member
consumes its retained slot, thereby refusing duplicates and descending order.

Status 0 is the predicate match only, 10 is the original evidence count error,
11 is its membership/order error, and 256 is unsupported private transport.
Neither output nor scratch are changed. The Rust fixture retains acquisition,
typed roster ownership, original error/result and all transaction and recovery
behavior. It observes the existing predicate invocation on the real frozen
SQLite replay of four actions and the lost-acknowledgement recovery. Both HIA
backends compare those exact observed loans and ordinary original helper
boundaries, not live data or a new database owner.

This does not train or independently evaluate a model, reinterpret local
Retain as NoUpdate, adopt anything, authorize execution, or change the service
budget or production selection. It does not close the model-loop gate.

## Separate opt-in consumed fixture

`python3 -B -m hia.tests.cell_adoption_replay_held_consume` exercises the
exact frozen original SQLite owner in a temporary test-only Cargo build. On
each actual replay invocation the same captured row bytes and candidate set
enter the statically linked Selfhost RAE1 artifact; its typed Result is checked
against the independent original result, then returned to the original
pre-transition caller. The same original action/retry/reopen assertions run
unchanged. The existing mandatory independent compare fixture is not altered.
The static native object cannot obtain a SQLite handle, process, or path. The
Rust owner crate retains its unsafe-code forbid; the single bounded FFI bridge
is external and present only in this private test build.

This path is Selfhost only. The stock Direct object has an `abort` import
and fails the reviewed import-free static linking boundary; it is deliberately
not relinked or patched here. Its earlier independent value comparison still
stands. The scoped private fixture is not a production fallback, new selection
authority, or end-to-end model loop.

The separate `--selected-task` test-only mode continues through the exact
original selected resident-task method after the fixture's two original
adoption databases are closed and reopened. It binds each re-read snapshot
and expected commitment to the original held SQLite callback guard. Original
Adopt consumes the candidate's first byte (81), while original Defer consumes
the predecessor's first byte (21). A candidate input against the deferred
owner still invokes no callback. These are actual callback bytes from the
original complete held version, not model inference or a trainer NoUpdate.

A distinct `python3 -B -m hia.tests.cell_adoption_replay_direct` opt-in
fixture uses the existing dynamically qualified Direct stock module and isolated
worker rather than statically linking its object. The temporary original
selected callback fixture sends only the bounded raw replay record over
private anonymous pipes and consumes a sequenced typed status after checking
the independent original result. The original owner retains the database,
its selection guard, and all task timing. The fixture has bounded record
counts/lengths and a separate supervisor, and passes no database/path/FD to
the native worker. It does not change the Selfhost link or any mandatory
workflow, production routing, or authority.
