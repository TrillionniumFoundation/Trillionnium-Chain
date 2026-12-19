# Borrowed native checkpoint carrier V45

The existing checked-bulk-fold profile selects the complete HIA checkpoint.
The boundary borrows the actual SQLite connection, transports read-only requests
and decodes the original 72-byte sequence/root value. HIA performs full replay,
context/root hashing and read-COMMIT completion. Expected/committed recovery
fences remain ignored and unchanged, matching the original public method.

Direct development run 04 compiles an actual 197-test M12 payment library with
the original Rust 1.95 opt0/debug2/assertion/overflow profile. All 33 selected
tests pass: nine V45, nine V44, eight V43 and seven V41; 164 other registered
tests are explicitly filtered. Strict all-targets Clippy passes. Both actual
Cargo G44 archives, both G45 archives and the actual executed ELF pass complete
native text/relocation and archive readback. All 1,578 inputs are stable during
that execution; its full actual ELF remains in the retained execution archive.

After execution, one new test statement received a whitespace-only rustfmt
change. The format record preserves both exact hashes and original test bytes.
The other 1,577 inputs, including every native production source, remain exact.
The formatted test is not relabelled as the earlier executed byte snapshot.
Complete workspace formatting now passes. New complete-library Direct and
integrated Selfhost observations retain their separate execution gates.

The new tests cover empty/cold journals, all six prefixes, UTF-8/binary inputs,
absent/zero/maximum measurements, cancellation, stale/foreign and real write
fences, five SQL refusals, one COMMIT with no writes, an outer transaction and
an actual 181-record bank crossing followed by corruption rejection. MockOwner
remains the explicit trusted application-boundary fixture.

The first three attempts failed before M12 execution: missing sparse V37
source, missing manifest-key sources, and nonempty native output on dependency
cache reuse. All failures remain separate; run 04 used a fresh target and
preserved every original source and output guard. The standalone 96-case
original/Direct/Selfhost producer comparison retains its own source interval.

Integrated Selfhost, complete current M12/Node and all 31 contexts remain open.
All 26 original packages remain, none are retired, and all nine whole-chain
gates remain OPEN. There is no production activation.

The original execution stdout is stored here as base64 JSON with exact size
and SHA-256 because its terminal blank line fails the original Git whitespace
gate. Decoding reproduces every observed byte. The unmodified raw log also
remains in the complete Direct run 04 archive; the failed gate is retained.
