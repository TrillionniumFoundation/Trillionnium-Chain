# Retained prepared ML-DSA-65 primitive execution

The two actual HIA backends passed the normal cached-signature comparison.
These are private primitive observations. They do not qualify a complete owner,
a service budget, package retirement or production activation.

| Observation | Selfhost | Direct |
| --- | ---: | ---: |
| Actual prepare calls | 12 | 12 |
| Actual cached verification calls | 28 | 28 |
| Actual unchanged native verification calls | 28 | 28 |
| Reuse passes | 2 | 2 |
| Signature differences | 0 | 0 |
| Old native handles created and dropped | 56 / 56 | 56 / 56 |
| Old native handles left live | 0 | 0 |

The 12 caches represent root-scoped role slots over eight distinct keys. One
cache is prepared per slot. Repeated signatures reuse the cache; they do not
reconstruct its key expansion. The accepted root capacity is unchanged.

## Complete retained build and runtime payload

[native-and-normal.tar.gz](native-and-normal.tar.gz) contains 189 members:
157 regular files, including 36 empty files, and 32 directories. It retains all
seven frozen source files, source/Core checks, both complete native builds,
actual libraries and objects, both normal runtime results, their cache and
message bytes, and command stdout/stderr. There are no symlinks. The raw file
payload is 5,981,486 bytes.

The compressed archive is 1,838,453 bytes with SHA-256
`bf023f444c8cbd1b497fe76d71662889d0dadc24acd6376e19f0071b5abc1286`.
The complete [member manifest](archive-manifest.json) records content identities
and modes. The [independent archive readback](archive-readback.json) confirms
every member, including empty files and the gzip footer, after durable copying.
The [frozen handoff](handoff.json) records exact sources, reports and image pins.

| Actual library | Bytes | SHA-256 |
| --- | ---: | --- |
| Selfhost | 271,288 | `20a60d58b5d7b8e79db721ca37482a844ded49c2ef1aa2c0de4a017f1fc1277f` |
| Direct | 287,728 | `f38edf383c0b86d73adcddec64b81edd8588763a55a69db9e7436ab072528d65` |

The source builder records `PRIMITIVES_BUILT_NOT_EXECUTED`; the independent
native observer records `NORMAL_PRIMITIVE_COMPARISON_PASS`. It checks the
source/image identities, actual call counts, immutable input/cache bytes,
guards, cleared workspaces, untouched tails and actual handle cleanup.

The frozen source design inside the archive predates native execution. Its
source-only status is retained unchanged; the later execution reports provide
the runtime observation. No archived receipt was rewritten to claim new work.

## Link to the actual original Rust API

The [message/input comparison](original-message-binding.json) binds seven
captured original release messages and their 12 real signature inputs to the
cached observations. This covers 24 calls per backend and 48 calls total.
The original execution and complete compact checkpoint are retained in the
[signed public API comparison](../../pq-release-bundle-v1/original-api-acc7/README.md).

The [comparison script](compare_original_messages.py) is the exact script that
produced the retained result. It is an evidence script using the recorded
workspace directory layout, not a standalone in-place qualification command.
It executes neither Rust nor native code. Its input hashes bind the existing
observations; the primitive runner did not itself execute the Rust oracle.

The rotation root and two signature inputs also match the accepted original
request. The original observer did not retain the rotation signing message, so
an exact original rotation-message comparison remains unperformed.

## Scope still open

The full owner lifecycle, exact current verifier/map attachment, rotation
prepared-work equivalence, ordinary acceptance prepared-work equivalence,
complete value-domain parity, full original crate test suite, allocation and
unwind behavior, service budgets, other targets, Node integration and retirement
are not accepted by this result. Internal native operation counts were not
instrumented, and the recorded elapsed times are observations only.
