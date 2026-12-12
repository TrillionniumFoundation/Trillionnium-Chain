# Native typed phase-frame assembler

This HIA kernel assembles RLFC0001 from an immutable certificate projection,
the 64 context/statement ID bytes returned by the binding stage, and the
same exact RLFI0001 committee frame admitted by the native committee stages.
It preserves the original enclosing body and every nested row byte, and
uses the quorum and roster from that one committee frame. It performs
framing, extent, capacity and count checks, not trust decisions. The caller
must retain provenance and invoke the native certificate verification.

The private input starts with RLFJ0001, expected phase as u64 LE (0 or 1),
64 pin bytes (context followed by statement), committee extent as u64 LE,
that exact RLFI0001 frame, then the exact raw-certificate projection. The
projection has vote-count word, 80-byte enclosing body and 176 bytes per
vote. On success the output is the canonical typed frame of length input
length minus 64; the suffix remains untouched. Status 1 is malformed
typed framing, 2 is insufficient output. Refusals preserve output; scratch
is never used. No new network or stored format is introduced.

Qualification connects actual native producer bytes to this kernel, checks
both native verified phases against the retained Rust release reader, and
confirms a corrupted commit fails in typed verification. This is an
assembly component, not a raw release owner or an activation path.
