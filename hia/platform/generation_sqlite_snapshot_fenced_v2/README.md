# Joined filesystem preflight and admitted SQLite read (M12)

One HIA continuation retains the exact pathname following the pinned journal
identity. It executes genuine no-follow inspections of the main path and
the `-journal`, `-wal`, and `-shm` sidecars through the TaskKernel provider.
A nonregular entry or unexpected errno stops it before requesting a SQLite
connection. Only after the four inspections does HIA move the same retained
pathname bytes into the read-only, no-follow open request.

On that provider connection the existing ordered native snapshot checks
schema and journal identity, validates structure through the existing native
Borsh classifier, and checks each row against its recorded event-chain
SHA-256. No result is published before the held read transaction finishes
and the provider connection closes.

Both pinned HIA emitters run against two unchanged original Rust journals,
an independent writer cut, a hash-consistent but malformed Borsh row, and
a real forbidden link at each filesystem position. The disposable carrier
limits all calls to its fixture; it does not admit filesystem or event values.

This pre-open path policy does not establish path-to-descriptor identity
or protect against path substitution between lstat and open. This is not
production integration, business-state replay, or recovery authorization.
