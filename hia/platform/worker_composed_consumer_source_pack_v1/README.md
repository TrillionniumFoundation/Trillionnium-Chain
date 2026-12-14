# Composed private/ingress Worker source carrier v1

This additive carrier delivers the complete private-v6 and ingress-v3 Worker
selection as separate original and selected source trees. Its schema is
`trnm.worker-composed-consumer-selected-source-pack.v1`; the private carrier and
every frozen native admission retain their original meanings.

## Complete source and artifact domains

The construction binding records the actual 556 original inputs, 549 native
inputs, and 11 effective sources used by the qualified two-owner construction
at reference `8a8ec149e279a1012152f0e4eeaf6794dc1aa8dc` and selected child
`cb3df368e0af9cf09b2522e5e96d27b2b0400883`. The new constructor admits those
source bytes and both native archive/linker-script identities explicitly.
Its own programs remain separately bound to each new real producer commit;
they are outside the construction input manifest and do not hash themselves.

A new selected candidate must be its genuine reference's sole child. The full
Git-tree change is exactly 17 paths:

- Four modifications to Worker `Cargo.toml`, `build.rs`, `src/main.rs`, and
  `src/commit_salt.rs`.
- Seven generated sources: the five private-consumer sources, the composed
  build module, and the ordinary ingress snapshot dispatch module.
- Six separately bound artifacts under Worker `composed_native_v1/`:
  `manifest.json`, `binding.rs`, `private.hex`, `private.ld`, `ingress.hex`,
  and `ingress.ld`.

The complete inverse must recover the four actual original Worker files.
Reference hashes never stand in for current selected bytes. The generated
binding is reconstructed completely from the actual package manifest and is
also covered by the genuine selected Git tree. It makes no self-hash claim.

The original 2,196-path include-bytes inventory remains unchanged. The reference
payload is its union with the pinned composed inputs and four explicit support
files. The selected payload additionally contains all thirteen generated source
and artifact paths. Both omitted pending-error bridge test modules are retained
as explicit formatting support. A distinct `COMPOSED_FILES_V1` inventory binds
every selected byte and both real commit identities.

The unchanged admissions still require 113 TaskLock, 142 Ack, 171 Log, 18
Ingress, 375 old private-owner, and 439 private-v6 inputs. Their original union
is 466 paths. The frozen private 435/9 source binding remains intact, and its
original-only admission must refuse selected Worker sources.

## Transport and provenance

The carrier retains the actual commit bytes and complete tree-entry rosters.
Portable verification recomputes Git identities without manufacturing a
repository. Every delivered byte and executable mode must match its genuine
tree entry. The caller supplies the expected reference commit, selected commit,
and manifest SHA256 through an independently trusted publication.

Reference extraction uses the unchanged Rust include-bytes inventory, then
adds separately bound composed/support files. Selected extraction uses the new
derived include-bytes inventory. The archive has deterministic metadata and an
exact manifest-first file roster. Extra, missing, duplicate, linked, mismatched,
or noncanonical entries are refused. Its independent archive round-trip is
verified before source-carrier acceptance.

Portable `verify` and `unpack` need Python and the delivered `tools` tree. The
tools include the exact pure transform/provenance dependencies. Retained Rust
extractor files contain construction paths and serve as construction evidence.
They do not replace the portable reader. Old private-carrier manifests are
rejected by this reader before payload extraction.

## Commands

Use the actual clean committed producer with the pinned Rust/HIA environment.
All output directories must be fresh and separate from source trees.

```sh
bash scripts/project-preflight.sh
python -B -m unittest hia.tests.test_worker_composed_consumer_source_pack_v1 -v
python -B -m hia.platform.worker_composed_consumer_source_pack_v1.pack prepare \
  --output /tmp/composed-pack-prepared
python -B -m hia.platform.worker_composed_consumer_source_pack_v1.pack create \
  --candidate /tmp/composed-pack-prepared/candidate-checkout \
  --output /tmp/composed-pack-created
```

`prepare` freshly builds both native owners and commits the exact seventeen
reviewed changes in a real separate candidate checkout. It does not execute
Worker tests. `create` records the external verification parameters in its
result. Once independently authenticated, those parameters select the reader:

```sh
python -B -m hia.platform.worker_composed_consumer_source_pack_v1.pack verify \
  --directory /tmp/composed-pack-created/round-trip \
  --manifest-sha256 "$MANIFEST_SHA256" \
  --reference-head "$REFERENCE_HEAD" --candidate-head "$CANDIDATE_HEAD"
python -B -m hia.platform.worker_composed_consumer_source_pack_v1.pack unpack \
  --archive /tmp/composed-pack-created/composed-source-pack-v1.tar.gz \
  --destination /tmp/composed-pack-independent \
  --manifest-sha256 "$MANIFEST_SHA256" \
  --reference-head "$REFERENCE_HEAD" --candidate-head "$CANDIDATE_HEAD"
python -B -m hia.platform.worker_composed_consumer_source_pack_v1.qualify \
  --carrier /tmp/composed-pack-created/round-trip \
  --output /tmp/composed-pack-build --target-dir /tmp/composed-pack-target \
  --manifest-sha256 "$MANIFEST_SHA256" \
  --reference-head "$REFERENCE_HEAD" --candidate-head "$CANDIDATE_HEAD"
```

## Delivered build and runtime scopes

The delivered-build gate freshly rebuilds the separate 19-object private and
six-object ingress owners, including their actual frozen-Ack compatibility
link. It compares content identities without rewriting construction paths or
historical manifests. Both carried archives and linker scripts must match.

The ordinary selected Worker builds directly from the verified non-Git payload
with the sole composed profile and feature. The gate checks the locked 28-member
Cargo graph, registry bytes, a noncached build, complete workspace formatting,
strict all-target Worker Clippy, and both native inspections of the same final
ELF. It retains all 60 globals and 35 public entries, the eleven private HIA
bodies, all six complete ingress native texts, and the unique private/ingress
caches. The exact three host dependencies remain, with no private/ingress DSO
or runtime search path.

Source and delivered-build acceptance do not execute the complete Worker
runtime. Complete runtime acceptance requires the actual same reference and
candidate pair: 390/404 unit tests, both five-test integration suites, the eight
private additions and six ingress additions, with every retained name executed.
Earlier source pairs and failed observations are never relabelled as a new
pair's result. This carrier does not retire Rust packages, qualify the whole
Worker or chain as native, or authorize production activation.
