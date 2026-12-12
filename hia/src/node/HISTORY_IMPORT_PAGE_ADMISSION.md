# Private History import page admission

This HIA unit ports the pure original `validate_page` check. A private
`HIAHIP01` frame supplies the five expected binary IDs from the trusted
owner side and the six actual observed byte strings from already decoded Rust-style UTF-8 fields.
This step does not decode UTF-8. HIA compares
the schema for the explicitly selected original profile, checks exact
lowercase hexadecimal network, parameter, genesis and cursor text, checks
the empty terminal-page rule, and accumulates the actual byte lengths of
the submitted packet strings, with the original 2,096,128-byte ceiling.

The immutable projection is at most 4096 bytes. Its header is the eight
magic bytes, then LE64 profile (0 legacy or 1 PQ), complete flag (0 or 1)
and count (0 through 64 for the private projection). The expected 32-byte
network, parameters, genesis, tip and after follow on bytes 32–191.
Bytes 192–239 give six LE64 observed lengths in schema, network, parameters,
genesis, tip and after order. The six exact raw strings follow directly,
then one LE64 packet text byte length per supplied packet. No trailing
bytes are allowed. Both output and scratch are untouched.

On a well-formed projection, return values preserve the original error
order: 1 `PAGE_CONTEXT`, 2 `PAGE_CURSOR` (also over 16 packets), 3
`EMPTY_PAGE`, 4 `PAGE_LIMIT`, or 0. A malformed private frame returns 100.
The suite executes the extracted original Rust check and both HIA backends
against identical ordinary observations and distinguishes private framing
refusals. This projection does not check packet text, decode signatures,
verify work or import anything. Neither native success nor the private
projection is a substitute for the Node owner checks.

    python3 -B -m unittest -v hia.tests.test_node_history_import_page_admission
