# Event and Progress append with the shared same-read owner

This additive version preserves the complete original Event/Progress serializer
and journal transaction. It introduces a sixth opaque diagnostic-owner output
and the fresh `WJLAP02` result tag. The input packet and 128-byte borrowed frame
remain unchanged. Timestamps come from the caller; this operation reads no clock.

The two Log objects contain the reviewed platform call boundary and the existing
genuine HIA serializer. Their only external native reference is
`trnm_worker_journal_append_v2`. The complete Ack-v2 archive supplies that one
append owner, its same-read immutable diagnostic mappings and its File cache.
The Log extension adds no reader image, cache or duplicate owner. Its qualification
shared library contains one actual Ack archive plus these two objects, enabling
ordinary mixed Ack/Event/Progress consumers of the same image.

The checked source composition retains the original allocation, serialization,
file effects and cleanup sequence. The raw failing read is never reopened. UTF-8
views cover the complete actual raw bytes; JSON views cover the exact original
untrimmed `str::lines` span. Existing append-v2 context/view/release calls handle
both errors. File resources and temporary serialization mappings have completed
their existing cleanup before control returns to the caller.

`build.py` freshly constructs the actual HIA encoder and platform constructor,
checks every encoder rename byte and relocation, and freshly builds the shared
Ack static owner. Frozen v1 sources stay unchanged. The thin static package lives
in `worker_journal_log_append_static_v2`; its final-ELF inspector checks both Log
objects and the same single shared Ack image in the actual executable.

The native component gate compares complete original Rust Event/Progress calls
against packet and borrowed entries, including full 64 MiB/100,000-record
capacity and failure precedence. Ordinary C11/C++17 consumers retain independent
same-read owners after pathname replacement/unlinking and mix all three entry
families. Native allocation, Rust panic/unwind, arbitrary kernel faults and
production activation remain separate claims. Full ordinary Worker selection
requires its own exact source, tests, formatting and strict Clippy acceptance.
