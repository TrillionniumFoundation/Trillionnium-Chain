# Five-owner selected source-carrier v4: exact delivery evidence

This archive records the completed source-carrier and delivered-build gate for
reference **a4050df0354ad5465d10a43be632be5b7803ea9d**, selected candidate **f32d47f808f633f4986e593a943273accab45bbf**, and constructor **c52665054667cec41fa4b6cad0f865ca8b945c52**.
The constructor is a separate authenticated tool provenance domain. The carrier
does not change the reference/candidate runtime pair, and this evidence commit
does not become another runtime candidate.

## Recorded result

| Gate | Actual result |
| --- | --- |
| Constructor source controls | 34 passed: 19 source/identity controls and 15 archive controls |
| Source delivery | Actual Rust include_bytes! extraction, archive write, unpack, and exact readback equality passed |
| Portable readback | Directory verification and a second unpack passed without Git or an HIA compiler in the execution environment |
| Delivered Cargo graph | 28 workspace packages and 157 locked registry packages; registry source bytes remained unchanged |
| Delivered Worker | Fresh locked, offline build passed from the extracted selected tree |
| Formatting and lint | Workspace cargo fmt --all -- --check and candidate cargo clippy --all-targets -- -D warnings passed |
| Final ELF | All five original component inspectors checked the same newly built executable: 32 native objects, 79 globals, 43 public symbols |
| Actual source intervals | Recorded R, C, and K before/after snapshots remained byte-identical |
| Runtime during this delivery | Not executed; Worker runtime and constructor runtime acceptance are both false |

The exact command arguments, exit codes, stream identities, source identities,
and component inspection results are in the
[delivery receipt](delivery-receipt.json),
[pipeline result](pipeline-result.json),
[compressed creation result](creation-result.json.xz), and
[compressed delivered-build result](delivered-build-result.json.xz).
XZ decompression reconstructs each original JSON byte sequence; the receipt
records both stored and uncompressed identities.

The delivered executable is **8,519,792 bytes**, SHA-256
a94a2edcf4b8153b920a3ec264a97867480f1d41ee7d285f11c45ea694a889a0.
The source archive is **29,246,168 bytes**, SHA-256
13113cea8caa16d704a54d2a5469e62efd69b052893d4da2f30f12d5524b79d3.
The carrier manifest is **30,005,817 bytes**, SHA-256
e7cdef930376e8af53280a9b8df823e72c7b33da0190bcdbc4292b72da8ef2fd.
Large source archives, extraction executables, and the Worker ELF are identified
here and remain outside this compact repository evidence archive.

## R, C, and K have different recorded roles

C is the genuine single-parent child of R with 27 changed paths: 15 effective
sources plus 12 generated artifacts, comprising 6 modifications and 21 additions.
The exact six-file inverse recovers the original business inputs. K supplies
the independently authenticated constructor and portable inspection tools.
The payload contains 2,415 reference files, 2,436 selected files, 677 constructor
tool files, and 70 generated native-inspection files.

The original Rust source extractor actually emitted the original 2,196-file
inventory. The selected extractor actually emitted the selected 2,436-file
payload. Generated native-inspection artifacts have their own pinned identities;
they are not represented as Git source blobs. The original component manifest
paths are preserved.

The frozen private-v6 manifest has no source_unchanged field. Admission checks
its actual before/after snapshots against the manifest's 428 source entries.
Both snapshots were transported with their original bytes. Archive expansion
is bounded before tar metadata parsing; the focused controls also cover the
strict file/member admission rules. The frozen v1 carrier code and construction
pin remain unchanged. Implementation and protocol details are in the
[carrier README](../../platform/worker_composed_consumer_source_pack_v4/README.md).

## Prior runtime evidence belongs to the original R/C pair

The separately completed full Worker gate ran **390 + 5 + 5** reference tests
and **423 + 5 + 5** candidate tests, with formatting and strict Clippy passing
for both roles. Its raw result is **942,610 bytes**, SHA-256
ca6c8f9ce679ed64e0d4b97cb0891e818a23ce99ec4e1b4eb0a2d24f6063d5f6.

Those prior results are retained at the following exact repository paths in
evidence commit 1f47a2d927dfecb032ffe678369b21a5a8eaa36a:

- [Original runtime result, XZ](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1f47a2d927dfecb032ffe678369b21a5a8eaa36a/hia/qualification/worker-private-ingress-v4/runtime-result.json.xz)
- [Runtime scope and exact R/C identities](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1f47a2d927dfecb032ffe678369b21a5a8eaa36a/hia/qualification/worker-private-ingress-v4/runtime-scope.json)
- [Original source/candidate publication receipt](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1f47a2d927dfecb032ffe678369b21a5a8eaa36a/hia/qualification/worker-private-ingress-v4/publication-receipt.json)

The existing publication receipt records normal source/candidate publication by
ProfHepta without force or a main-branch change. It does not record publication
of K or of this evidence commit. These fixed evidence references are verified
against local committed Git objects; their remote publication follows the
integrator's normal branch publication.

## Preserved observations and scope

The [first whitespace-gate failure](initial-whitespace-failure.json) and its
[exact output](initial-whitespace-failure.stdout.raw) remain intact. That run
stopped before commit and before running the 34 controls. The correction removed
one additional EOF blank line from each of the new pack.py and test files.
The committed constructor then passed
[all 34 controls](source-controls-result.json), with the
[original test summary](source-controls.stderr.raw) retained.

The earlier [precommit inspection probe](precommit-review-closure.json) checked
the 70 relocated native-inspection inputs against an existing candidate ELF.
Its fresh_worker_build_accepted and worker_runtime_accepted fields remain
false. The new delivered-build result supplies the fresh-build evidence.

[Actual source-interval identities](actual-source-intervals.json),
[build environment](build-environment.json),
[build tools](build-tools.json), and authoritative
[delivery job status](delivery-job-status.json) /
[source-control job status](source-controls-job-status.json) are retained here.
A directory-only verification receipt makes no archive round-trip claim; only
the create operation that performed write, unpack, and equality reports it.

This delivery retires no Rust packages and makes no whole-Worker, whole-chain,
production-activation, or new runtime claim. Repository-wide Markdown acceptance
remains the separately recorded open historical-target gate; this metadata
change verifies its newly added links and preserves that existing observation.
