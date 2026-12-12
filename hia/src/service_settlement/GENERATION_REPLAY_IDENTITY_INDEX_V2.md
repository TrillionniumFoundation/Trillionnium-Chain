# M12 private in-memory replay identity indexes

The kernel owns a caller-retained, initially zeroed, fixed 589,840-byte
mutable span. Two little-endian counts precede 4,096 insertion-order
record/task pairs and 8,192 operation-key/record-row pairs. All keys are
exact 32-byte values. There is no deletion or replacement. The namespaces
are distinct, with one shared operation map for both Intent and Settlement.
Operation append names an already inserted record ID.

The immutable request is a tag and a 32-byte key (0 record lookup, 1 task
lookup, 2 operation lookup), or a tag and two 32-byte keys (3 insert record
and task, 4 insert operation and record). A successful request publishes
the LE u64 record row index. Failed requests do not write to either mutable
span: 1 missing record/key, 2 duplicate, 3 full, 101 malformed and 102
capacity. The caller must keep the arena exclusive and cannot restore an
untrusted arena by presenting it as an initialized one. This is not an
on-disk representation. Linear exact scans are bounded; no service-budget
qualification is claimed.

Both native backends are checked against Rust BTreeMap value semantics across
full capacity. The first entries use record, task and operation identities
extracted from actual, locked original, cold-reopened SQLite journals.
The component does not validate record payloads or grant durable replay
ownership, authorize operations, or claim production performance.
