# Bounded native trained-CCT reader for ordinary Int257

The private reader publishes a standard ordinary Int257 input directly
from the bytes of a completed CCT training report and the same CCT request
that produced it. Native code, not the host, extracts each signed result
weight from its 40-byte update record, selects the unchanged request
router, validates all signed narrowing, reorders the model to
`base, router, delta-0, delta-1, delta-2`, and copies the held probe bytes.
The existing stock ordinary arithmetic consumes the exact emitted packet
without change; the adapter contains no forward dot products or routing.

## CHOR0001 byte frame

The 24-byte header is the tag `CHOR0001`, then two LE64 words giving the
physical CCT request length and held count (1–64). The following spans are,
without padding or trailing bytes:

1. Whole CCT00001 input starting at 24 (physical length at most 606,384).
   This reader checks its tag, reserved word, submitted count, and all row
   frame widths/masks/labels, including exact end of the last row before
   any report bytes. Original training owns source content validation.
2. Exact CCT output `154280 + 104 × c`, where `c` is derived inside HIA as
   the smaller of submitted count and remaining steps from the request.
   The report trailer's active and remaining words must match. Weight
   entry 0 is at `30880 + 80 × c` relative to report start; later entries
   use stride 40. The report is not interpreted as a packed weight array.
3. Held rows, each 257 signed LE32 features (1,028 bytes), all within
   [-8,8], with final bias 8. Each is copied without host/native arithmetic
   on its values.

Three router rows (771 LE64 values) are read from CCT request offset
74,128. Model domain for all 3,855 selected values (3,084 report weights
and 771 router values) is [-32,767,32,767] before narrowing. Result is
`15424 + 1028 × held_count` bytes. Maximum input is 833,136 bytes and
maximum output is 81,216 bytes, within unchanged stock caps. Output
prefix is written only after all guards pass; output suffix, input,
and unused scratch are unchanged. Status 100 is a malformed or
inconsistent frame, 102 is inadequate output capacity, 103 is an
out-of-domain coefficient, 104 is an invalid held feature/bias.

The verification uses both stock CCT outputs verbatim and follows with
both unchanged stock ordinary engines. It compares complete input
packets and 64-row output reports against the canonical models from the
locked original Rust Cell trainer and the corresponding genuine locked
Rust `PreparedModel` ordinary call, across zero, one, and two active
rows. The native path never decodes/reconstructs a weight in Python.
Negative controls include source/report/held cross-span framing, late
router/update coordinate overflow, malformed held features, and
unchanged output/scratch on every refusal.

This is a multi-call qualification seam. The host joins exact byte spans
and retains custody; the adapter checks layout and selected numeric
domains, not cryptographic origin or that a genuine training result
could not have been swapped. A one-call reuse of the current ordinary
`f0` would still need offset-aware internal stage helpers or checked
whole-ABI subloan support. Core rejects offset/length `borrow.read` and
does not recognize `buffer.slice` in the pinned stock compiler.
This module is not production dispatch, model adoption, proof, restarts,
persistence, source authority, or independent held provenance.

    python3 -B -m unittest -v hia.tests.test_cct_ordinary_input_reader
