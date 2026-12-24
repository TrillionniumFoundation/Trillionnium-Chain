# Worker JSON-only audit line measurement

audit_jsonl_line_measure.hepta exports
trnm_worker_audit_jsonl_line_measure_hia_v1 through the private
f0(readbuf, mutbuf, mutbuf) -> u32 profile.

Input is the complete WJL1 frame described in audit_jsonl_line.md. The same
wj_json_row body and original helper owners check presence, every individual
UTF-8 field, exact extent, required strings, integer widths and canonical
zero payloads for absent values.

Success returns the exact JSON-only byte count, with no LF. The count is
nonzero and at most 0xfffffffd. Invalid data returns 0xffffffff; a
nonrepresentable input or result returns 0xfffffffe. Header/magic/mask
validation precedes input representability, and complete row validation
precedes result representability, matching the emitter's order.

An empty output span is sufficient for every valid representable row.
The entire supplied output and scratch spans remain unchanged on success
and failure. Input is always immutable. The three regions must be disjoint.
Measurement neither allocates output nor writes a prefix to report length.

The caller measures one row, allocates the exact required result plus its
private contract guards, and invokes the separate emitter. Both successful
lengths must agree before a complete UTF-8 String is returned. Only then does
the existing handler perform write_all(JSON), followed by write_all(LF).
Measurement does not authorize serializing later rows early, changing output
creation order or replacing the seventh native index phase.

The measure component explicitly includes the new owner's wj_json_row and
wj_json_close and separately lists each original helper owner. Existing row,
batch, JSON and display sources remain unchanged. The shared Direct/Selfhost
suite and isolated large-span utility verify this entry against the actual
locked Rust/Serde output.
