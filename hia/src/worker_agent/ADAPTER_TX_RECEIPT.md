# Active Worker bounded adapter receipt parser

The private portable `f0` consumes one valid UTF-8 captured output of at most
8,192 bytes, returns the exact original normalized 8–128 ASCII hex digits
as little-endian u16 length and bytes, or reports absence (1). Status 2 is
outside the private ABI (malformed UTF-8 or insufficient/oversize buffers).
No returned bytes change on absence or rejection. The required output extent
is 130 bytes; the 36,224-byte scratch holds UTF-8 scalars and an ordered
literal table, not process or authorization state.

It preserves the active original parser's **144** literal priorities and
first valid match per representation. The five successive representations
are old raw text, quote/escape normalization, delimiter and dash folding,
Unicode whitespace folding, and removal of original control/invisible
fillers. A final original raw-token fallback runs only after all passes
failed. This is a bounded parser of existing adapter output, not a new
accepted alias, transaction receipt validator, or CLI execution surface.

The existing mandatory Worker retry identity uses exact locked original Rust
and genuine original persisted commit/reveal receipts read through their
original acknowledgement JSONL owner. The portable HIA result is compared
to the actual old parser's persisted inputs/outputs, all 144 original
literal cases, existing Unicode cases and boundary controls. The original
process owner and its separate process-cleanup qualification stay unchanged.
The original active `main.rs` parser is preserved independently; no
production routing or authorization changes.
