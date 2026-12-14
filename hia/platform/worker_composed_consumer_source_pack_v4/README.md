# Five-owner ordinary Worker source carrier v4

This module transports the exact private/read/CAS/flush/task-lock Worker
candidate and the programs needed to verify and build its delivered bytes.
It uses the fresh `trnm.worker-composed-consumer-selected-source-pack.v4`
schema. The existing v1 carrier implementation, construction pin, original
source inventory and frozen owner admissions remain unchanged.

## Three real source domains

| Domain | Meaning | Authentication |
| --- | --- | --- |
| R | Actual original Worker source | Externally selected reference commit, raw commit bytes, complete Git tree and selected payload blob identities |
| C | Actual five-owner candidate | Externally selected candidate commit; one parent R; exactly six modified and twenty-one added paths |
| K | Carrier constructor and portable tools | Independently selected constructor commit, raw commit bytes, complete Git tree and actual delivered tool blob identities and modes |

K may equal R. No ancestry relationship is inferred for K, and no Worker
runtime result is attributed to K. The constructor can therefore deliver an
already qualified R/C pair without creating another candidate or changing the
pair's source identities. Every business, native or transform input included
among K's portable tools must match the corresponding R Git entry and pinned
raw source identity. K's genuine tree alone cannot authorize different
business bytes.

The construction pin is derived from the actual package for R
`a4050df0354ad5465d10a43be632be5b7803ea9d` and its direct child C
`f32d47f808f633f4986e593a943273accab45bbf`. Its source maps retain 665 original
inputs and 628 native construction inputs. The candidate contains fifteen
effective source files and twelve package files. The six overwritten originals
have an exact inverse; the physical original journal remains unchanged, and
its selected derived module retains the reviewed conditional reference code.

The actual five components contain 19 private, 6 ingress-read, 4 replacement,
1 flush and 2 task-lock objects: 32 objects and 79 distinct defined globals.
These are five selected native owners within the ordinary Rust Worker. This
carrier does not retire a Rust package or establish whole-Worker or whole-chain
native completion.

## Source and inspection payloads

The original 2,196-entry `include_bytes!` inventory is preserved byte for byte.
Its original-only admission continues to refuse the selected Worker. A
separate derived v4 inventory includes every effective source, package file
and explicitly declared delivery support file. The constructor compiles and
runs real reference and selected Rust extractors against the actual R and C
checkouts. No reverse projection is passed off as current selected source.

The outer carrier has five entries: `manifest.json`, `reference/`, `selected/`,
`tools/` and `derived/`. The complete Git trees authenticate all tracked path
identities; only the declared source/tool payload universe is materialized.
The carrier makes no complete-worktree or historic archive-checkout claim.

`derived/native/` contains a separately pinned closure of generated inspection
artifacts from the actual package output: original composition and component
manifests, archives, linker scripts, complete native objects, required embedded
images, private source-before/after snapshots and the original partial-link/Ack
evidence. These artifacts retain
their exact original bytes. They have no invented Git blob provenance, and
their old absolute diagnostic paths are not rewritten to resemble a new
construction. Portable inspection uses the relocated files explicitly and
the unchanged component inspectors, after their identities have been checked
against the actual C package and the new construction pin.

The frozen private v6 component has no `source_unchanged` field. Its original
before/after snapshots must be equal to its manifest's `sources` map and to
the pinned R source identities. Other component schemas retain their own
explicit `source_unchanged` requirement. No field is inserted into an old
manifest to make these interfaces appear uniform.

The generated Rust binding is reconstructed independently in full, including
all source identities, five archives and scripts, all member rosters, per-role
globals and the combined globals. It is authenticated by the actual C Git
tree. It never claims to contain its own hash. The embedded composition value
must match the canonical sorted, two-space JSON plus final newline identity.

## Scope of each gate

| Operation | What it proves | What it does not claim |
| --- | --- | --- |
| `verify` | Exact externally selected manifest; genuine R/C/K proofs; complete declared directory bytes, modes, original admission, inverse, package and inspection inputs | Archive writing, archive readback, Worker build or runtime |
| `unpack` | Bounded extraction under the fixed v4 manifest admission, followed by the complete directory verifier | A newly executed Worker runtime suite |
| `create` | Actual committed R/C/K source intervals, real Rust extraction, deterministic archive writing, unpacking and equality of the resulting directory receipts | Runtime acceptance for K or a different R/C pair |
| `qualify` | Fresh locked offline Cargo build from the extracted selected source, exact locked registry source bytes, workspace formatting, strict all-target Clippy and five complete owner inspections in the same final ELF | Execution of the retained Worker tests or a new native compiler run |

The directory receipt has the separate
`trnm.worker-composed-consumer-source-directory-verification.v4` schema. It
contains no `source_pack_round_trip_verified` field. Only the constructor adds
that fact after actual archive write, unpack and receipt equality.

Runtime acceptance belongs to its separately retained full Worker result for
the precise R/C commits and source intervals. Neither a portable reader nor a
build-only result imports a previous runtime PASS. Failed construction,
transport or build observations are preserved in their own output directories.

## Commands

Run project preflight in the real constructor checkout before changing or
committing its source. Commit the new module and exact real input pin before
creating a carrier. R and C must be clean genuine checkouts; all outputs must
be fresh paths outside the source and native artifact directories.

```sh
python3 -B -m hia.platform.worker_composed_consumer_source_pack_v4.pack create \
  --reference /absolute/reference-checkout \
  --candidate /absolute/candidate-checkout \
  --native-directory /absolute/actual-package/native \
  --output /absolute/fresh-carrier-output \
  --reference-head a4050df0354ad5465d10a43be632be5b7803ea9d \
  --candidate-head f32d47f808f633f4986e593a943273accab45bbf \
  --constructor-head ACTUAL_COMMITTED_K
```

For portable verification, run from the delivered `tools/` directory using an
explicit Python interpreter. Supply the manifest digest and all three commit
identities from the separately retained creation receipt. The verifier never
selects its expected manifest or K identity from untrusted payload metadata.

```sh
python3 -B -m hia.platform.worker_composed_consumer_source_pack_v4.pack verify \
  --directory /absolute/carrier \
  --manifest-sha256 EXTERNALLY_SELECTED_SHA256 \
  --reference-head a4050df0354ad5465d10a43be632be5b7803ea9d \
  --candidate-head f32d47f808f633f4986e593a943273accab45bbf \
  --constructor-head ACTUAL_COMMITTED_K
```

`unpack` takes the same four expected identities with `--archive` and a fresh
canonical `--destination`. The public command uses the fixed v4 admission.
The archive cannot supply executable validation code. The transport rejects
links, special entries, duplicate or undeclared members, noncanonical paths,
prefix collisions, altered hashes or modes, missing files and bounded-size
violations. Its serializer and deterministic writer reuse the frozen v1
codec; the v1 implementation is not modified.

The reader counts the complete gzip expansion into an owned temporary file
before invoking the tar parser. A bounded read/seek interface also limits
extension metadata reads that occur before the parser yields a logical file.
Ordinary file content is read in fixed chunks; nonzero trailing tar data is
refused. Logical payload limits are therefore distinct from, and accompanied
by, the total expanded-input and parser-read limits.

Run the build from the extracted `tools/` directory, selecting the actual
paired Rust 1.95 toolchain and the existing locked registry cache explicitly:

```sh
python3 -B -m hia.platform.worker_composed_consumer_source_pack_v4.qualify \
  --carrier /absolute/carrier \
  --output /absolute/fresh-build-output \
  --target-dir /absolute/fresh-cargo-target \
  --rustc /absolute/pinned-toolchain/bin/rustc \
  --cargo-home /absolute/existing-cargo-cache \
  --manifest-sha256 EXTERNALLY_SELECTED_SHA256 \
  --reference-head a4050df0354ad5465d10a43be632be5b7803ea9d \
  --candidate-head f32d47f808f633f4986e593a943273accab45bbf \
  --constructor-head ACTUAL_COMMITTED_K
```

The build gate refuses ambient Cargo configuration or compiler wrappers,
uses the committed feature/profile pair, removes the HIA compiler environment
and keeps a fresh target directory. Cargo receives `--locked --offline`.
The carried native archives are linked directly; the ordinary Worker is not
executed by this gate. Every command preserves complete output, time bounds,
executable identities and before/after carrier checks.

Run the source and archive controls from the committed constructor checkout:

```sh
python3 -B -m unittest hia.tests.test_worker_composed_consumer_source_pack_v4
```

The codec's synthetic byte-transport controls do not enter native admission.
Source controls use genuine current Git proof bytes and the actual pinned
construction; positive native delivery acceptance requires the real carrier
and extracted build gates above.
