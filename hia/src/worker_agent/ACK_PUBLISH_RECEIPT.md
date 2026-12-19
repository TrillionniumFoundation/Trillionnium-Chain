# Worker final ACK receipt fields

`ack_publish_receipt.hepta` is a bounded private, two-stage selector for
the original receipt fields sent to `append_ack`. It is not the ACK
classifier, adapter scheduler, or reader that selects older records.

A seven-byte mode-zero request supplies signed i32 bits, current
presence, and previous presence. The five-byte result is a source tag
and two zero u16 values: no receipt (0), current unchanged (1), or ask
for older bytes (2), only for original duplicate exit code 9 without
current receipt. This preserves lazy older value access. Mode one takes
the selected older UTF-8 value (up to 8,192 bytes) and returns either
absence or tag 3 with little-endian u16 start and extent into that same
unchanged string. The only operation is original outer whitespace,
control and invisible-filler trimming; receipt wrappers and opaque
contents stay intact. Status 1 leaves the output untouched on invalid or
out-of-profile input. Scratch stays unchanged.

The existing locked Worker test executes the original task lock,
classification, ACK/Event/Progress appends and fresh owned readback for
four fixed benign cases. Only the adapter outcomes are injected, as
typed values; no process or transaction is sent. The independent original
staging baseline and both actual native decisions yield the same final
files and outcomes, with the whole original fallback for older text
longer than 8,192 bytes. Production and the original workflow are unchanged.
