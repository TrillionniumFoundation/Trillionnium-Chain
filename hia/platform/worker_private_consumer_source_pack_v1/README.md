# Selected private Worker source carrier v1

This version delivers the actual private consumer v3 as two separate source
payloads: the retained original and the selected candidate. It preserves the
original embedded inventory and its 439-input v6 admission, the frozen 435
original / 9 effective r4 binding, and every older native admission.

## Explicit source membership

The original embedded inventory currently contains 2,196 paths. The reference
payload adds exactly these versioned delivery-support files:

| Path | Purpose |
| --- | --- |
| `scripts/refresh_distributed_source_inventory.py` | Run the unchanged, identity-pinned native admission program against actual original bytes. |
| `tests/fuzz/fuzz_targets/support/work_certificate.rs` | Resolve the ordinary Node test module referenced through `#[path]` during `cargo fmt --all`. |

These two paths remain outside the frozen original inventory and the 435/9
binding. They are copied from the real reference commit, separately declared in
the carrier, and must be identical in the selected commit. The support module's
formal-vector macros do not make this a full Node build qualification.

The selected payload contains four exact modifications to Worker `Cargo.toml`,
`build.rs`, `src/commit_salt.rs`, and `src/main.rs`, plus five generated files:

- `trillionnium/crates/trnm-worker-agent/private_submission_v6_build.rs`
- `trillionnium/crates/trnm-worker-agent/src/private_native_v6/custody.rs`
- `trillionnium/crates/trnm-worker-agent/src/private_submission_consumer_tests.rs`
- `trillionnium/crates/trnm-worker-agent/src/private_submission_dispatch.rs`
- `trillionnium/crates/trnm-worker-agent/src/private_submission_v6.rs`

The present reference and selected payload counts are 2,198 and 2,203. The
constructor derives those counts from the unchanged inventory and the exact
versioned additions, and checks every byte and executable mode against the
corresponding real Git tree.

The six unchanged native admissions require respectively 113 TaskLock, 142 Ack,
171 Log, 18 Ingress, 375 old private-owner, and 439 private-submission-v6 inputs.
Their union plus the original static inputs is 466 paths. All are present. The
complete inverse of the nine selected sources must recover all four actual
original files. The original-only v6 admission must still refuse the selected
payload at its source-identity boundary.

## Real provenance and transport

Both sources must be clean, separately identified Git checkouts. The candidate
must have the actual reference as its sole parent, and the complete Git-tree
change must be exactly the four modifications and five additions above. The
carrier retains real commit bytes and the complete tree-entry rosters; the
portable reader recomputes their Git identities without creating a repository
or synthetic Git metadata. Each delivered source blob and mode must match its
corresponding tree entry.

The caller supplies the expected reference commit, candidate commit, and
manifest SHA-256 through an independently trusted publication. Values copied
only from an untrusted archive are not external authentication.

The original Rust extractor uses the unchanged `FILES` include-bytes inventory.
The selected extractor uses a distinct derived `SELECTED_FILES_V1` inventory
that binds both actual commit identities and all five additions. Its two
delivery-support files are explicit entries. The original extractor's two
support files are copied separately and verified against the same real tree.
The selected inventory never replaces a tracked source in either checkout.

The gzip/tar carrier has a fixed manifest-first member roster, regular files,
exact modes, deterministic metadata, and no links or undeclared entries. The
constructor verifies an independent extraction of the complete archive. The
delivered `tools` directory contains the reader and its two original Python
helpers, all separately bound to the reference commit. Portable verification
and unpacking need Python, not Git. Retained extractor `.rs` files contain the
construction host's absolute include paths: they are construction evidence,
not standalone portable rebuild entry points.

## Commands

Run from the clean committed producer with the existing pinned Rust and HIA
environment. All outputs must be fresh directories outside the source tree.
The commands preserve raw stdout, stderr, command limits, actual source
intervals, and failed observations.

```sh
bash scripts/project-preflight.sh
python -B -m hia.platform.worker_private_consumer_source_pack_v1.pack prepare \
  --output /tmp/private-pack-candidate
python -B -m hia.platform.worker_private_consumer_source_pack_v1.pack create \
  --candidate /tmp/private-pack-candidate/candidate-checkout \
  --output /tmp/private-pack-created
```

`prepare` commits only the exact nine reviewed changes in a new candidate
checkout using the existing qualification materializer. It does not execute
Worker tests. `create` records the three external verification parameters in
its `result.json`. After obtaining those parameters from a trusted publication:

```sh
python -B -m hia.platform.worker_private_consumer_source_pack_v1.pack verify \
  --directory /tmp/private-pack-created/round-trip \
  --manifest-sha256 "$MANIFEST_SHA256" \
  --reference-head "$REFERENCE_HEAD" --candidate-head "$CANDIDATE_HEAD"
python -B -m hia.platform.worker_private_consumer_source_pack_v1.pack unpack \
  --archive /tmp/private-pack-created/selected-source-pack-v1.tar.gz \
  --destination /tmp/private-pack-independent \
  --manifest-sha256 "$MANIFEST_SHA256" \
  --reference-head "$REFERENCE_HEAD" --candidate-head "$CANDIDATE_HEAD"
```

For a portable reader, run these `verify` or `unpack` operations from the
delivered `tools` directory with `python -B`; it neither manufactures a Git
identity for the source payloads nor relies on the construction include paths.

## Separate delivered-Worker build qualification

```sh
python -B -m hia.platform.worker_private_consumer_source_pack_v1.qualify \
  --carrier /tmp/private-pack-created/round-trip \
  --output /tmp/private-pack-build --target-dir /tmp/private-pack-target \
  --manifest-sha256 "$MANIFEST_SHA256" \
  --reference-head "$REFERENCE_HEAD" --candidate-head "$CANDIDATE_HEAD"
```

This gate executes from the actual reference producer, rebuilds the unchanged
19-object static owner, and compares it with the carried r4 archive. It builds
the ordinary selected Worker directly from the non-Git extracted payload,
checks the locked Cargo graph and complete registry bytes, runs workspace
formatting and strict Worker Clippy, and inspects the final ELF. All 43 native
globals, 23 public entries, and 11 genuine HIA instruction bodies must remain;
the exact three host dependencies are admitted, with no private shared owner
or runtime search path. Command environments explicitly use the C locale.

Source round-trip acceptance and delivered build acceptance are distinct.
Neither runs the complete Worker runtime suites. Full 390/398 unit tests and
both five-test integration suites remain the separately recorded actual Git
domain qualification, and results can only be composed for the same actual
candidate identity. A complete Git-tree identity is retained for omitted
paths, while byte-interval qualification covers the explicitly materialized
source domain. No result claims all archived worktree bytes, full workspace
runtime qualification, model efficacy, or production activation.

Focused source-role, inverse, provenance, transport, and delivery-support
controls are included in ordinary Python discovery:

```sh
python -B -m unittest hia.tests.test_worker_private_consumer_source_pack_v1 -v
```
