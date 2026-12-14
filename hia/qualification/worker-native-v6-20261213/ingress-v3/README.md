# Same-read UTF-8 ownership and actual Worker qualification

The versioned ingress component retains the actual failed-read allocation and
its original native diagnostic. Its 19 v2 inputs remain byte-identical. The
artifact is 840,056 bytes, SHA256
`2759d68403c83b2c5ba863016d850664d8c76d0cb8fb27f3ed0799b5a2608201`.

## Observed source intervals

[Author qualification](author-qualification.json) passed before the root CI
evidence-path integration. The root then executed the full component gate on
the integrated source: [receipt](root-qualification.json),
[before](root-source-before.json), [after](root-source-after.json), and
[unittest stream](root-unittest.log). All 197 component inputs remained equal;
the root wrapper completed in 44.705 seconds. These are source-byte-bound
component observations, not acceptance of an entire later repository commit.

The [complete root archive](root-observations.tar.gz) preserves every regular
file from the actual root evidence directory, including command streams,
observations, actual compiled consumers, native construction and copied source
inputs. Its [index](root-archive-index.json) records every member's byte count,
SHA256 and mode. Every member was independently read from the completed archive
and compared with its actual source file. No prior output was synthesized.

The original Rust dependency build was reused from the explicit path in the
receipt. Its original source, lock, feature graph, tool and artifact identities
were checked before reuse and after execution. That separate dependency-build
directory is **not included** in this archive; its presence is not implied by
the phrase complete root archive. The author interval's full raw directory also
remains separate and is not silently replaced with root output.

The gate covers 816 UTF-8 original/native pairs, an actual complete 64 MiB
history, three UTF-8 lifetime histories, 3,133 genuine Serde error pairs,
318 success pairs, five JSON lifetime histories, 64 safe parallel reads,
16 ownership compile/link refusals and four C/C++ consumers. The public standard
UTF-8 validator constructs the genuine error from retained immutable bytes;
its additional validation cost is explicit.

## Reusable Worker gate

[Focused controls](qualifier-migration-controls.log) passed all 26 tests:
12 actual-source/complete-outcome controls plus 14 migration inventory controls.
Independent review identified and fixed the omission of root `tests/` from the
physical source scope. Workspace fmt traverses the actual fuzz support module
referenced by the ordinary node test. Its original declaration remains intact.

The new full qualifier requires a clean genuine producer and produces a genuine
child candidate. It has not yet completed its own end-to-end run at this point.
The previously observed original/candidate Worker failures remain in the
[parent evidence directory](../README.md). Equal failures never count as
acceptance. The full original test rosters, all deadlines, strict Clippy and
final native ELF requirements remain enforced.

## Remaining boundaries

The frozen v2 combined native deadline remains OPEN. Ordinary Worker ingress
and flush selection, arbitrary allocator/unwind/protection/release failures,
multiple dynamically loaded Rust owners, cross-target behavior and retirement
are not accepted by this component gate. The selected distributed source-pack
route and complete new Worker qualifier require their separate actual results.
No production activation or whole-chain-native claim is made.
