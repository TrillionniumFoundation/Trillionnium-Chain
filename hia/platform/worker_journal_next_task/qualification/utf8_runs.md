# ASCII runs in the genuine HIA UTF-8 validator

`sp_utf8` carries the cursor, last byte and string length in HIA block parameters
while scanning ASCII. It writes `utf_at` and `utf_byte` once at a run boundary.
Non-ASCII lead, continuation, overlong, surrogate and maximum-codepoint branches
retain their original logic. The complete returned context remains identical,
including state left by earlier non-ASCII bytes and the empty-string case.

Existing parser callers own the complete scratch span and admit `string_len`
within it. There is no new public size limit. Intermediate state before traps
on invalid private extents, concurrent observers of private context, and Rust
panic/unwind identity are outside this helper contract.

The exact historical helper in `legacy_utf8.hepta.txt` has SHA256
`42888832b27eaecd3bc0f7749d8aa5687fc83a538a0a0cd30d657ad1e1acec20`.
Four controls in `hia/tests/test_worker_journal_utf8_runs.py` compile both helpers
through actual Direct and sealed Selfhost paths. They compare the return,
all 512 context bytes plus canary, unchanged raw input and complete scratch;
an independent UTF-8 decoding check also verifies each status. Every native
invocation retains its 60-second limit.

The 1,389-input corpus on both backends covers every byte at ASCII boundaries,
valid/invalid multi-byte boundaries and truncations, seeded bytes and ASCII runs
through 65,536 bytes. It yields 2,778 pairs and 5,556 actual native calls. These
controls supplement the complete unchanged Rust parser-consumer suites.

The combined parser changes only `sp_string` and `sp_utf8`. Four product builders
retain one exact source/Core/wire/object identity; next-task also binds its
complete new instruction extent and ABI identities. Both historical `.txt`
helpers and qualification documents are explicitly source-bound. Compiler and
object-profile requirements retain their original scope.
