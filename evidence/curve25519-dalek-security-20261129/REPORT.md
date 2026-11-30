# Dalek 5.1.0 dependency continuation: local qualification

## Result and scope

This candidate resolves the observed `RUSTSEC-2026-0620` policy refusal in both
Chain dependency graphs under the original policy and the same advisory database
commit. The two original lockfiles change only the `curve25519-dalek` version
and registry checksum. Existing source bindings are continued explicitly;
historical snapshots, security obligations and activation decisions are retained.

The final affected metadata suites passed 308 controls: 307 retained controls
and one new dependency rollback control. Seven retained native signature tests
passed with the actual pinned Rust 1.95.0 toolchain in a fresh target directory.
The original workspace formatting check and final whitespace check passed.

This is a local dependency and compatibility result. It is not a complete
workspace or cross-platform CI pass, an AVX-512 execution qualification, a
whole-chain security proof, or a useful-work/training performance result. The
full original CI contract entry remains locally incomplete because the sparse
checkout lacks an unrelated original test input. Its guard was not changed or
bypassed. Complete committed-source CI remains necessary.

## Exact source and vulnerability

The sole base is
`1380c06d25f35f1fe6e6d7ceda4b13ecfe378cfd`, tree
`ee246e35de896f8388b55ed13d26228fdbab5430`, the existing
[Chain #1037 candidate](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1037).
The implementation diff has 17 existing paths, 111 insertions and 46 deletions.
Its complete raw Git diff is retained in the evidence archive with SHA256
`7e33ea4a6e9af322cb88161dd811866413e87dbbb7c989e8c42054e91dd8248b`.
No production Rust source, Cargo manifest, profile, workflow, dependency policy,
runtime deadline or backend-selection setting changes.

The original quality artifact `15324744137` contains one vulnerability error
for `curve25519-dalek 5.0.0` in each native and fuzz graph. Its 672,988-byte ZIP
has SHA256
`fa2a0ab7b76bf726effd90db257b78b1b56d01eba55c9998b1c83280d889e528`.
The original complete check JSONL files and supply-chain manifest are retained
inside this evidence package. The large advisory archive is identified by its
original bytes, SHA256 and public Git commit instead of duplicated here.

The [upstream issue](https://github.com/dalek-cryptography/curve25519-dalek/issues/934)
describes incorrect scalar-multiplication results in the AVX-512 implementation
for adversarially chosen Edwards/Ristretto inputs. The affected backend must
actually be selected; the advisory does not establish that this Chain build
used it. The [upstream repair](https://github.com/dalek-cryptography/curve25519-dalek/pull/933)
was incorporated in 5.1.0. The preserved advisory and source review distinguish
the unaffected serial, Fiat, AVX2 and x-only paths from the affected path.
No backend is disabled as an alternative to upgrading.

The release has additional source changes besides the arithmetic repair. The
reviewed `src` trees contain 20 changed or added Rust files and no removed Rust
file, including canonical decoding APIs, scalar arithmetic changes and added
regressions. The full upstream comparison and source bytes are retained; the
GitHub comparison's 300-file response limit was not mistaken for complete
release coverage. The separate complete Rust source trees supplied that scope.

## Normal dependency resolution and identities

Normal Cargo resolution produced exactly the anticipated two-field change in
each lock. The first offline fuzz resolution failed because the existing
`libfuzzer-sys` index entry was unavailable. Normal online registry resolution
and both subsequent locked fetches succeeded. The failed offline attempt remains
in the evidence and was not relabeled as successful.

| Input | Final identity |
| --- | --- |
| Native lock | SHA256 `a502db1b61b7318ed9619890be2acae2b53aedd4539a7e9770d9849bb5921d4e`; Git blob `d26255730e3c5500742c0ca1c941b109a44d51ae` |
| Fuzz lock | SHA256 `a04de14631d729ac7de8028d50ba29bb69925b49a493d53724661e4ee62c1b13`; Git blob `a15bedeeb16c468aae3d4b0e8225395e787b2df1` |
| Downloaded 5.1.0 crate | 366,637 bytes; SHA256 `94c1aa5a9b7626ed65ac0cf5ea9d4f1547af89017fbac20bd4de40022fff516f` |
| Crate VCS identity | `d0d2dd7863decd4db8e05d7c575c16cdca94b83b`, path `curve25519-dalek` |
| Actual Rust compiler | `rustc 1.95.0 (59807616e 2026-04-14)`; binary SHA256 `bff349e72704ff70bc08a234a3847338e797065bbedde5e556808bc87b7bf7c6` |

The archive checksum matches the official registry entry, its VCS metadata
matches the official release source, and all 20 changed Rust files match their
independently fetched official Git blobs. The package's Rust minimum remains
1.85.0. Normal/build dependency metadata and feature maps of 5.0.0 and 5.1.0 are
equal. The existing `ed25519-dalek 3.0.0` requirement accepts 5.1.0, so no manifest
edit is required.

An independent comparison checked all 188 native and 155 fuzz package records,
all dependency edge values, and exact raw bytes outside the two changed fields.
It also checked the unchanged CI contract's shared-version rule for 151 shared
package records and its unconditional local dependency rule for 70 edges.
All 26 workspace package manifests remain byte-identical to the base. This
bounded comparison is recorded separately from the incomplete full CI entry.

## Current bindings and preserved history

The dependency identity flows through the root dependency register and current
composition, joint qualification, W1 lifetime, W1 implementation mapping, and
current corpus. Only necessary identity values and one explicit W1 review note
change in those JSON contracts. The independent read-only verifier checks that
all other sections retain their values.

The current corpus has 59 replacements instead of 57 because both lockfiles
already belong to the frozen corpus. The 2,613 frozen pins, 34 additions, and
2,647-path union remain fixed. All actual union Git blobs were compared with
their declared current values. Frozen input files retain their original bytes.
The final current-map SHA256 is
`1dc0995ac39b7ff961455af0ba309795b42b973acbef6df45297db278f26f2d6`;
the canonical current union digest is
`66700ba10ca58531d9fdca656c2d2b9b129fb9b31d2aaa12757faf81a13a5dc4`.

Two historical root-register tests originally inherited the live lock hash.
Their first run on the new candidate passed 50 of 52 cases and failed those two
historical digest checks. The correction explicitly restores their historical
lock input `86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e`.
Both complete corrected input dictionaries equal the original base dictionaries;
no historical expected digest or rejection assertion was changed.

| Historical input | Initial candidate digest | Original and corrected digest |
| --- | --- | --- |
| 45-path snapshot | `6226cb8de3320cd4800d0a24298c8628bbdbee107816f4449e5553646cce31be` | `8cfc6a3d9a0347cb8bd7e6c41f5286523d85bba48b3b392922ad8aae8c8d2435` |
| 46-path snapshot | `da6fa94063ad509b68dde8418637fc5f0846b0b296f6fc00ada9b360595a5b4c` | `c6366414d2ecc0bc598a2a4143be69ceb5091555a70dd50dfb94a04b35fb69ec` |

The new rollback control first replaces 5.1.0 with the old 5.0.0 record and
requires source-hash rejection. It then rewrites the declaration to match the
reverted file and requires rejection against the independently reviewed source
snapshot. The original rustix rollback control remains intact.

## Executed validation

| Scope | Result |
| --- | --- |
| Root register | 52/52, comprising 51 retained cases and one new rollback control |
| Current lifetime composition | 60/60 retained cases |
| W1 current lifetime | 14/14 retained cases |
| W1 current implementation mapping | 16/16 retained cases |
| Joint qualification | 35/35 retained cases |
| Fixed current and retained corpus roster | 131/131 retained cases, 18 current plus 113 retained; no skipped or unexpected cases |
| Affected original source readers | All completed successfully while retaining their HOLD/unknown qualifications |
| Native RFC 8032 integration | 2/2 retained vector cases |
| Native library signature controls | 5/5 exact retained selectors, covering typed weakness/canonical order, small-order/noncanonical rejection, tamper rejection, owned-key round trip and fixed textual decoding |
| Original workspace formatting | PASS |
| Final whitespace check | PASS |
| Full original CI contract entry | Incomplete locally; required unrelated source input absent from sparse checkout |

The corpus runner uses the original roster SHA256
`f9ff508f211fd8e6e14c80428ec8d06eb1ccf56c4715f9d3b9c88cb9ce62f899`.
It completed once in 247.565 seconds; no case was removed, skipped or retried.
The complete named observation and raw test log are included.

The native build retained the repository's original test profiles, default
features, compiler and backend selection. It used a new empty owned target and
two compilation jobs. There were no injected Rust flags. Cargo's actual emitted
5.1.0 artifacts and executed binary identities are recorded. The RFC test binary
has SHA256 `84b45e0bcd3ee630901e31a72b26d48626e27abff9aeeff069bbee5445804e58`;
the library test binary has SHA256
`93842ed0f34f016901b8d6c1fc8620f0aca8bc9be9d087e6a87f500e3aaebdfb`.
These tests do not assert execution of an AVX-512 backend or the complete workspace.

### Dependency policy

Both graphs executed the original policy argument sequence:

```text
cargo-deny --manifest-path <manifest> --config deny.toml \
  --all-features --frozen --format json \
  check advisories licenses bans sources
```

The normal advisory fetch produced exactly the original failed CI's database:
commit `ea5dfbd1213db9152043a034f2838f9cbf7a2585`, tree
`5299522bf5618dabbda5a0d4af61c7aae4410daf`, canonical RustSec origin and a clean
worktree. The unchanged deny policy SHA256 is
`c4543ba5da36d0dea6480d39e107b77efe3f4c6dfc6d86723c1c794407472954`.

| Graph | Original advisory errors | Candidate advisory errors | Retained bans/license warnings | Candidate exit |
| --- | --- | --- | --- | --- |
| Native | 1 | 0 | 8 / 5 | 0 |
| Fuzz | 1 | 0 | 8 / 4 | 0 |

License, bans and sources have zero errors in both candidates. All retained
warnings remain visible. The official release binary reports cargo-deny 0.20.2
and has SHA256 `b329e25933d01c36dd7c47d84ea5716694f9b7caf53a5003d45674703a8ed54a`.
It is a different build from the original CI's 0.20.2 executable, whose SHA256 is
`20cf3f92d873bb262075c3b8539e65c1dc0aed9cf89946e5e292b546b491e2ff`.
This difference is retained rather than claiming identical binaries.

These are the actual original underlying policy checks. The committed-source
`run_supply_chain.py` wrapper was not represented as executed on an uncommitted
working tree. No source-pin marker was fabricated for it.

## Failures, preparation and limits retained

All 36 claimed commands have completed receipts and complete raw subprocess
logs. Eight commands exited nonzero. The complete index lists each argv, source
identity, start/end time and log hash. There is no unaccounted claimed command.

The failures are the initial offline fuzz resolution, the two historical test
input failures within one root-register run, two W1 entry attempts that ran zero
tests because original sparse inputs were absent, a joint import failure, a
joint run with 35 setup errors because original documents were absent, and two
CI-contract entry attempts. Original W1 and joint inputs were restored from
exact base blobs, preserving both failed attempts and later outcomes. Initial
partial-clone restoration errors and broad read-only scans with unavailable
objects are also retained; they are not full repository coverage evidence.

After restoring the CI contract's original import helper, the full entry refused
the missing `test_useful_cell_numeric_v1.py` input. That unrelated scope was not
expanded for this dependency change. The guard and its requirement remain
unchanged. The independent shared graph comparison above does not replace this
entry or complete native/Clippy/cross-platform CI.

The code source was frozen before the final native and corpus runs, and the
same 17 path identities still match after formatting. Preparation and the
historical fixture correction have separate recorded source states. A small
read-only evidence-index assembly error, caused by the earliest receipt lacking
a byte-count field, is retained; it changed no source or test outcome.

Existing pressure, useful-work, model quality and native source-control failures
remain independent. Older Hepta cargo-deny failures are not attributed to this
Chain advisory without their own evidence. No production activation or claim
of closed quantum-security obligations follows from this result.

## Evidence layout

The binary evidence archive contains the exact implementation patch, initial
plan and preparation script, official registry/upstream review inputs, every
claimed command's raw log and receipt, the original failed policy logs,
historical fixture input dictionaries, source freeze, emitted binary identities,
and the independent preservation/shared-graph verifier and result.

`FILES.json` lists every archive member's size, SHA256 and Git blob. Packaging
omits duplicated wrapper console tails, a redundant base64 transfer buffer,
full executable/crate binaries, and unrelated prior environment binaries.
Their applicable identities and provenance are retained. The original advisory
database archive is referenced by its complete hash and public commit; its
advisory text and all original policy outputs are included.

Reproduce only in an appropriately provisioned checkout of the final candidate
using the original repository gates. The observations do not authorize changing
their thresholds, backend, retry policy or source rules.
