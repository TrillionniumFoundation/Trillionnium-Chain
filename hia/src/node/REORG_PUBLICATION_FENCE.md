# Private native reorganization publication fence

This bounded HIA gate receives the typed original publication expectation and
the actual staged SQLite values. In one invocation it compares the active
tip, generation and state slot; the old and new reorg tips, generation,
cursor and done flag; and the exact sorted event projection. The original
Node executes its unchanged ancestry, state, event, durability and recovery
logic. The only live caller here is a disposable test observer before COMMIT.

The private input starts with expected and actual one-byte event counts,
each at most 64. Next is the fixed 216-byte metadata area:

- Expected old and target hashes, expected generation and cursor.
- Actual active hash, generation and state slot.
- Actual reorg old and new hashes, generation, cursor and done.

Each hash is exactly 32 bytes and each integer is little-endian u64. The
expected then actual event bands follow in the existing publication ABI's
48-byte format. The physical extent must equal this layout exactly.
The expected target binds both published target fields, expected generation
binds all three generation/slot fields, and the entire eight-byte done
field must equal one. The input is read-only; output and scratch are
untouched. Status is 0 for a matching fence, 1 for an event difference,
2 for a metadata difference and 100 for malformed framing. Shape is checked
first; metadata then precedes events. These are private statuses, not
public Node error categories or authority.

In the disposable real five-event reorg, both native backends must refuse the
altered typed cursor and altered event identity separately, without changing
the selected SQLite rows. Each refusal cold-reopens with all pending facts
unchanged. An explicit test-only retry with exact fields commits all five
events and leaves a concurrently held SQLite WAL read snapshot unchanged.
No fixture retry is automatic, no COMMIT ambiguity is covered, and no
production connection or state owner crosses this native boundary.
