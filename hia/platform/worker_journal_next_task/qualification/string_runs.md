# Ordinary runs in the HIA journal string decoder

`sp_string` retains its scan cursor in HIA block parameters while reading a
contiguous run of ordinary JSON string bytes. A run ends at the input boundary,
a quote, a backslash, or a raw byte below `0x20`. Stored strings copy the complete
run with one HIA `buffer.copy_range` and update the decoded length once. Ignored
strings advance the cursor without writing the scratch arena. No host parser or
host string operation implements this decision.

This is a local implementation change in
`hia/platform/worker_journal_next_task/authoring/generate_state_parser.py` and its
generated `hia/src/worker_agent/journal_state_parse.hepta`. The public parser
entry already checks that the context has at least 512 bytes and that scratch
is at least the complete raw input length. The private function relies on this
existing caller contract; it introduces no payload limit or alternative public
capacity rule. The decoded string cannot exceed the encoded raw input extent.

## Preserved observations

The quote, escape, hexadecimal, Unicode scalar, surrogate, raw-control, and
error-return blocks retain their original logic. UTF-8 validation still occurs
after the closing quote for stored strings. This preserves the original
ordering when an earlier invalid UTF-8 sequence is followed by a later raw
control character. A stored raw control consumes that character before its
error position is recorded; an ignored raw control does not. Ignored strings
continue to use the original different UTF-8 and surrogate rules.

For every admitted private call, the final complete context and scratch bytes
are retained, including the decoded prefix on an error and the untouched arena
tail. The new scan changes intermediate cursor updates during the private call;
those intermediate writes have no concurrent observer in the existing caller
contract. The raw input remains read-only.

## Frozen reference and actual native controls

`legacy_string.hepta.txt` contains exactly one historical HIA `sp_string`
function, SHA256
`8b5a75e4b2cdf020607de0803bfd224aaa7bd6b4b73c25e1b9dead653238f307`.
The transformed function has SHA256
`7f42e2d795313904d4fb7c82e458f87e06b6d4f4559d3d3cecf686054547a30a`.
The reference is HIA source rather than an assembly replacement or a hosted
behavior model. Its `.txt` file must be explicitly included in source admission
because the general HIA source glob does not select that suffix.

`hia/tests/test_worker_journal_string_decode_runs.py` builds both function
versions through the real Direct and Selfhost backends. Selfhost executes the
exact sealed native compiler image. ELF import/export, relocation, machine-code
identity and source-interval checks remain enforced. Each old/new pair compares
the full result, raw input, 512-byte context plus canary, and complete scratch
arena, rather than only success codes or decoded text. The ordinary owned
fixture spans retain the existing 1 MiB ceiling and each native call retains
the existing 60-second budget. These small controls do not replace the actual
64 MiB component qualifications.

The four methods check generated-source and frozen-reference identity, literal
and escaped strings, every selected truncation and escape byte, surrogate
boundaries, raw-control error positions, and deferred UTF-8 validation in stored
and ignored modes. Independent assertions check decoded values and selected
error positions in addition to old/new agreement. The first successful isolated
run passed 3,906 pairs and 7,812 native calls: 612 literal/escape pairs, 2,076
truncation/surrogate pairs and 1,218 control/UTF-8-order pairs. All nine captured
source inputs remained unchanged.

Both versions use the same current `sp_utf8` helper, allowing the separately
qualified UTF-8 optimization to compose with this test. This module makes no
claim to qualify the `sp_utf8` transformation or the complete original Rust
parser. Complete unchanged-Rust decoder, typed-read and snapshot qualifications
remain mandatory for the combined parser. Existing single object/text pins,
the next-task ABI identities and linked text extents must be regenerated from
the final combined source; multiple acceptable pins are not introduced.
