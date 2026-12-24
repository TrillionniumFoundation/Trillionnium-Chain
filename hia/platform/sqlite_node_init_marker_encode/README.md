# Exact original SQLite initialization marker encoder

This pure HIA module accepts exactly 96 bytes: the original typed genesis,
parameters and schema hashes in that order. It emits the original fixed
234-byte canonical JSON with lowercase hexadecimal values, no whitespace
and no trailing newline. A bad input or short output is rejected before
any store. The source and scratch are never modified, and output beyond
byte 234 is untouched.

Independent byte tests cover every input byte value and refusals with both
pinned HIA compilers. The same locked original Node fixture separately
creates and reads back the canonical marker with the original encoder.
A reversible test-only substitution then uses only the checked HIA
output as expected bytes inside original create, sync and cold recovery
for both original SQLite storage profiles. The exact marker bytes and
active outcomes must equal the original-only runs. No production caller,
adapter or recovery authority changes.
