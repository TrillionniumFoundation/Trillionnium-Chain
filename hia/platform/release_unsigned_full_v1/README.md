# Full-domain V0 unsigned release validation

This candidate replaces the fixed-cardinality unsigned fixture boundary with a
wide-count HIA entry for the original accepted V0 value domain. It validates and
hashes the source declaration, artifacts, software bill of materials, required
package membership, builder provenance and final bundle binding. It does not
verify a signature or advance a release authority.

The source of the original behavior is
[`trnm-release-bundle/src/lib.rs`](../../../trillionnium/crates/trnm-release-bundle/src/lib.rs).
The public entry is `verify_release_bundle_v0`. Its original caps are 4,096
artifacts, 100,000 SBOM packages and 100,000 build inputs. The required-package
slice has no separate cardinality cap. The previous 64-, 128- and 256-slot HIA
entries remain unchanged.

The new standalone program is
[`release_unsigned_full_v1.hepta`](../../src/release_bundle/release_unsigned_full_v1.hepta).
Its 79 functions comprise 66 byte-preserved existing HIA functions, ten adapted
functions, and three workspace-layout helpers. The authoring generator selects
the old component graph's explicit functions and records their exact identities
in [`source-binding.json`](source-binding.json). Runtime validation, comparison,
sorting, membership and SHA-256 execute in HIA. No Python or Rust callback
implements those operations for the candidate.

## Original function boundary

The entry composes the original behavior of these methods in the original order:

| Original operation | Candidate behavior |
| --- | --- |
| `verify_release_bundle_v0` top-level checks | Name/version and nonzero declarations, original artifact/SBOM cardinalities |
| `ExactSourceV0::validate` | All six nonzero source identities and the original dirty flag |
| `ArtifactEntryV0::validate` | Complete declared fields, original text and 128 GiB declared-size limits; original first invalid/duplicate order |
| `SbomPackageV0::validate` | All package fields, name/version uniqueness and required-key membership |
| `BuilderProvenanceV0::validate` | Original nonzero fields, original input cardinality, canonical digest before per-input validation, and name/source uniqueness |
| `ExactSourceV0::canonical_digest` | Original domain and six fields plus dirty flag |
| `ArtifactEntryV0::canonical_digest`, `ReleaseBundleV0::artifact_set_digest` | Complete original member transcript and full-struct ordering |
| `SbomPackageV0::canonical_digest`, `ReleaseBundleV0::sbom_digest` | Complete original member transcript and full-struct ordering |
| `BuildInputV0::canonical_digest`, `BuilderProvenanceV0::canonical_digest` | Complete original sorted inputs, count, identities and linked digests |
| `ReleaseBundleV0::canonical_digest` | Original framed domain, name/version, source/rosters/provenance, previous digest and signer identity |
| `ReleaseSignatureVerifierV0::verify_release_signature` | Pending: unsigned execution stops immediately before this callback |

The Rust reference must observe the unchanged public verifier. Its deliberately
refusing test callback distinguishes reaching the signature boundary from a
verified release. A transport status of zero means that the unsigned checks
reached that boundary. It is not an original successful authorization result.
Any extracted-item comparison must be identified separately from complete-crate
execution; neither comparison alone qualifies a Node integration or retirement.

## Wide-count local ABI

The entry uses the existing upstream six-scalar borrowed-buffer convention:

```c
uint64_t f0(const uint8_t *input, uint64_t input_bytes,
            uint8_t *output, uint64_t output_bytes,
            uint8_t *workspace, uint64_t workspace_bytes);
```

Each span denotes a distinct live allocation for the duration of the call. The
input is immutable; all indexes and intermediate digests remain in the supplied
private workspace. Output publication happens only after the complete unsigned
validation succeeds. The function retains no pointers or state after returning.

| Input offset | Size | Meaning |
| --- | ---: | --- |
| 0 | 1,067 | Existing fixed V0 header: name/version lengths and fields, protocol/signer/signature-set declarations, exact-source fields |
| 1,067 | 8 | `RBFULL01` |
| 1,075 | 8 | Artifact count, little-endian `u64` |
| 1,083 | 8 | SBOM count, little-endian `u64` |
| 1,091 | 8 | Required-package count, little-endian `u64` |
| 1,099 | 8 | Build-input count, little-endian `u64` |
| 1,107 | `877 * artifacts` | Existing full artifact records |
| Following artifacts | `1351 * packages` | Existing full SBOM records |
| Following SBOM | `772 * required` | Existing required name/version records |
| Following required keys | 320 | Seven provenance declarations, provenance digest, previous-bundle digest and bundle digest |
| Following fixed provenance | `578 * inputs` | Existing full build-input records |

The old three `u16` count positions at header bytes 4–9 are no longer read. Normal
producers leave them zero. Names and individual fixed text lengths retain their
existing representation because their original valid-field maxima fit it. In
particular, required-key records can represent every key that can match a valid
SBOM entry, including repeated keys. There is no independent required-count cap.
The total frame must match the complete declared row extents exactly.

Let `N = max(artifacts, packages, build_inputs)`. The workspace requirement is:

```text
3232 + 48 * N bytes
```

This is calculated and checked inside HIA. It includes a bounded member-hashing
area, the actual digest transcript, two actual `u64` index banks and five retained
digests. Sorting uses mergesort over the actual number of rows. Required-key
membership uses binary search in the actual sorted package index. A repeated
required key consumes no additional sort storage. This does not preallocate the
original maximum when a smaller value is supplied.

Each completed transcript is passed to the existing SHA-256 helpers with its
actual byte length as the limit. This allows the original 100,000-entry SBOM and
build-input domains without inheriting the older wrapper's 2,098,176-byte cap.
The unchanged limit-aware helpers still validate the complete supplied span and
the SHA-256 length accounting.

On unsigned success, the first 168 output bytes contain the bundle, exact-source,
artifact-set, SBOM and provenance digests, followed by the original two
little-endian `u32` counts. Larger output and workspace tails remain outside the
algorithm's needed ranges. Business errors preserve the old unsigned transport
codes. Codes 100, 102 and 103 identify this local typed-frame, caller-capacity and
native-helper boundary respectively; they are not new original Rust errors.

## Construction and ordinary comparison

The generator and builder take an explicit immutable source repository. They
never edit that repository or its frozen component graph:

```sh
python -B hia/tools/generate_release_unsigned_full_v1.py \
  --hia-root /absolute/original/hia --output /absolute/candidate --check

HIA_TOOLCHAIN_ROOT=/absolute/pinned/hepta \
python -B hia/platform/release_unsigned_full_v1/build.py \
  --repository /absolute/original --backend selfhost \
  --compiler /absolute/exact/E3.elf --output /absolute/fresh/build
```

The builder verifies the actual pinned checkout, Core program, exact native
compiler, object symbols, link result and source bytes through the build. It
records compilation separately from execution. Both backends compile the same
HIA program. The unmodified upstream Direct borrowed-buffer ABI has a 1 MiB
per-span limit; Direct comparison therefore uses normal values within that
limit. Original maximum-cardinality comparisons use the actual Selfhost entry.
This does not claim that Direct has qualified those larger buffers.

Initial ordinary smoke observations cover one, two, 17 and 257 records per roster,
including valid 512-byte names and the complete 168-byte projection. These are
independent Python expectations only until the separately retained Rust
differential report succeeds. Full original-cardinality execution, complete
original crate tests and actual callback/acceptance integration have separate
results and must not be inferred from compilation or these initial cases.

The complete-crate reference builder is `run_reference.py`. It requires an exact
Git producer, the real pinned Rust compiler and offline Cargo inputs; it links
`reference.rs` to the Cargo-emitted original crate. It records whether the
unchanged crate was built and does not label that build as its full test suite.
`observe.py observe --reference ... --selfhost ... --direct ... --output ...
--full` requires that actual reference build before running its twelve normal
specifications. The large specifications include 4,096 artifacts, 65,536 and
100,000 packages or inputs, 100,001 repeated present required keys, and the
combined original roster maxima. It compares the complete 168 output bytes,
preserves input identities and allocation guards, and checks source/library
identity through the observation. Those runnable stages are separate from a
recorded successful original differential.

## Remaining connection to the live release owner

The next boundary is the real
`PqReleaseAuthorityV1::accept_bundle` in
[`pq_release.rs`](../../../trillionnium/crates/trnm-release-bundle/src/pq_release.rs).
It requires the original prechecks and missing-role order, this unsigned result,
the actual same-call native PQ callback, its private non-cloneable quorum
observation, and the original state checks and atomic acceptance continuation.
The existing rotation/recovery owner explicitly leaves that API open.

No caller-provided verification flag, independently replayable quorum token or
second copied authority can complete that connection. Calling ordinary `accept`
after independently verifying a callback would repeat the mathematical work and
would not establish the original same-call optimization or its resource behavior.
Callback integration, whole invalid-value-domain parity, allocation/panic parity,
durable authority, Node use, the service resource budget, other targets,
production activation and package retirement remain pending.
