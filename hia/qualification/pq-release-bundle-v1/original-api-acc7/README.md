# Complete original API and normal signed HIA comparison

The fresh complete original crate build, its normal public API execution, and
the independent comparison with the retained native run passed. Original Rust
business code and Cargo.lock were unchanged. This is a normal-corpus result;
full original tests and remaining owner, service and retirement gates stay open.

## Actual execution

The original `trnm-release-bundle` build used genuine commit
`017149cc83a910426d39eda5f1e63e515c7e8e2f`, `--locked --offline`,
`--no-default-features --features pq-root-v3`, and the complete crate. Its driver
checked 1,830 source files, 162 locked registry packages, actual Cargo artifact
graph and rlibs, tool binaries and runtime shared libraries. All execution
intervals remained unchanged. The real `PqReleaseAuthorityV1::accept_bundle`
used its unchanged RustCrypto implementation with no signature-acceptance stub.
Build took 74.8918 seconds; original API execution took 13.7710 seconds.

| Comparison | Actual result |
| --- | --- |
| Five bundle acceptances | All five actual 248-byte native returns equal the complete original API's 168-byte unsigned and 80-byte release results |
| Public owner state | Initialization and all nine subsequent event states match exactly |
| Ordinary acceptance | Two actual public states match; native return bytes were not captured and are not claimed compared |
| Rotation | Real NodeSoftware key replacement followed by successful new-root acceptance |
| Recovery | Eight events replayed; actual recovered state matches; original non-installing recovery preserves its live owner |
| Native buffers and lifetime | All five bundle inputs, guards and output tails unchanged; zero remaining native handles |

The native side is the exact Selfhost image in
[the same-call normal archive](../runtime-acc7/README.md). The comparator reads
these separately retained actual observations; it does not execute a verifier.
Native expectation fields are not counted as captured return bytes.

## Source and artifact binding

The third comparison checks the actual image, native build receipt, seven
complete compiled HIA units and all 171 uniquely mapped current producer inputs.
This includes 133 HIA-directory files: 36 source inputs, C/assembly bridges,
headers, builders, generators, bindings, component graph and lock files. The
remaining inputs include project boundaries, original layouts and manifests.
All 308 recorded aliases must match their unique file identities. Fifteen
external tool and retained-object identities are separately listed as archived
pins; their historical paths are not claimed read again. All 202 files actually
read by the comparator are rechecked at its end.

| Artifact | SHA-256 |
| --- | --- |
| Input-only corpus, 2,037,453 bytes | `f263391e60acb90719218f478fb072927274bf1d7a3a80e2e80ac83ce61a71b3` |
| Original executable, 6,666,304 bytes | `15ebd60f08094d21e8a00e1817cca562c261bd3f9ca457d7f93d80f40031687c` |
| Original observations, 13,699 bytes | `448b3bf8fa8f47b6f7917cfa3277eac605b6753286d7d0f002bcd7b84e548c82` |
| Actual native image, 1,776,752 bytes | `f66b3e49067a410b786703747b5919511ac9716f91aa370f24674a0f58a2bde4` |
| Current comparison, 161,259 bytes | `65b47154f783550c5e07e74268b163037939ac6a39c4fee9da57d10e41c183f5` |
| Current comparator, 18,023 bytes | `d40ef187d122e904b34e3b2ec42ec940dbae0efbb2d3b3ee12a189b4a7e3cafb` |
| Build/observe archive, 4,013,268 bytes | `d4dcec6735b0dcde90b75902c66f6067e5fc1db7fc5c49b88483e70ac736c9b9` |

The original Rust tree is `590c080d68b458b7cfc574ed368bb7bfc271a63c`;
its original `config/pon` tree is `00f3fa4911d2e27aa759361dc87c4533efd0963e`.
Later plan edits are not substituted for those trees.

## Retained records and limitations

[complete-observations.tar.gz](complete-observations.tar.gz) contains 57 payload
files and one manifest: every build/observe checkpoint, command and raw stream,
the reference executable, complete source inventory, artifact graph and library
bindings, exact corpus and requests, actual responses, and the first two
comparison records. It does not duplicate every original source or Cargo target
file. Every member's bytes, mode and hash, plus gzip CRC/tail, were read back;
see [archive-readback.json](archive-readback.json).

[source-binding-comparison03.tar.gz](source-binding-comparison03.tar.gz) adds the
current comparator, current result and restart-retention record. Its complete
readback is in [comparison03-archive-readback.json](comparison03-archive-readback.json).
The separate native archive retains its original 180 members.

Attempt 01 rejected a source identity because four composed HIA programs were
mistakenly mapped to smaller top-level files. Its failure remains in the first
archive. Attempt 02 bound the complete compiled programs and source closure and
passed. Independent review then expanded current-source binding to include C,
headers, builders and other recorded producer files. Attempt 03 passed with all
those identities unchanged. The earlier observation remains an observation of
the retained image and is not relabelled. No Rust or native runtime was rerun or
rewritten for these comparison changes.

A separate 149,563,226-byte complete source/target archive was verified in
temporary memory, but insufficient workspace capacity prevented its durable
copy. The subsequent restart removed that archive. It is not delivered or
claimed available. All compact actual checkpoints and the evidence listed
above had already been saved and remain intact.

Reproduce using the
[original reference instructions](../../../platform/pq_release_bundle_v1/README-original-reference.md)
and [compare_normal.py](../../../platform/pq_release_bundle_v1/compare_normal.py).
The current result is [comparison.json](comparison.json). The original execution
receipts retain their own stage scope; the later differential is separate.
Full original crate tests, prepared work, allocator/unwind equivalence, full
owner integration, persistence, budgets, other targets, production and
retirement remain unaccepted. The lifetime bridge is still C17.
