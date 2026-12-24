# Private Worker adapter diagnostic text truncation

The retained Worker calls `truncate_for_error` for inert text already
produced by its stdout/stderr decode and trim. This separate HIA entry
implements only that pure formatter, not the preceding decode, process
output, adapter invocation, classification or where text is displayed.

Input is `WET00001`, an unsigned LE64 scalar limit, and up to 65,536
already-typed UTF-8 bytes. It validates all UTF-8 first. Each Unicode
scalar counts once, including combining marks and joiners; it does
not count grapheme clusters. Text within the limit is copied exactly.
Truncation copies the first limit scalars then emits the original
`…(truncated, N chars total)` with the shortest decimal total. Zero
limit, empty text, and preserved embedded NUL are distinct.

Output is an LE64 byte width followed by those exact bytes. Wrong
framing, invalid UTF-8 or the private input cap returns 100. Insufficient
output returns 102. All refusal leaves input, output and scratch bytes
unchanged. No text is sent, executed, sanitized or treated as authority.

The original call sites and complete formatter source are hash-pinned.
The differential compiles the unchanged formatter with project-pinned
Rust and verifies exact outputs on both stock HIA backends.

    python3 -B -m unittest -v hia.tests.test_worker_adapter_error_truncate
