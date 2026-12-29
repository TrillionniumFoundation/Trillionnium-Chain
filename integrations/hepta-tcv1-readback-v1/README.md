# TCV1 readback using the native Hepta artifact types

This standalone program compares the complete staged contents of an independently pinned Chain TCV1 with its declared TCM1 members and constructs Hepta CellArtifactManifestV1 groups. It uses the [Chain version reader](../../trillionnium/crates/trnm-data-availability/src/cell/version.rs) and [Hepta's artifact types](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26b5b860643ba82f8ce475b364257d4a92e355b2/codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle.rs). Neither library needs an overlay. This is an opt-in data interoperation experiment. There is no publication, owner mutation, CURRENT selection, model execution, training, settlement or activation.

## Reproduce

Keep a clean checkout of this candidate and a sibling named hepta-private-ci at 26b5b860643ba82f8ce475b364257d4a92e355b2. Make sure the Chain checkout has reference commit 660e56ddb933c9a30740599d86ea932d07dc6f5e in its local Git history. Use Python 3.11 or later and Rust 1.95 on Linux x86_64. Run from the Chain root.

    bash scripts/project-preflight.sh
    cd integrations/hepta-tcv1-readback-v1
    python3 -B sources.py
    export CARGO_TARGET_DIR="$(mktemp -d)"
    cargo build --locked
    cargo test --locked
    cargo fmt -- --check
    cargo clippy --locked --no-deps --all-targets -- -D warnings
    python3 -B compare.py "$CARGO_TARGET_DIR/debug/hepta-tcv1-readback"

[The input check](sources.py) compares 352 Chain paths and 168 Hepta paths with reference Git blobs. The separate workspace has 7 path packages and 114 registry entries matching the corresponding Chain lock coordinates and checksums. This is a selected-input check. It does not enumerate extra local files, authenticate the toolchain or qualify the two complete workspaces. Use the [standalone lock](Cargo.lock). The original workspaces keep their own locks and the local Hepta getrandom patch stays explicit.

[The example](compare.py) writes four independent deterministic members, runs the compiled program and reconstructs both repositories' digest encodings in Python. Its vector is [defined separately](../../scripts/cell_complete_version_vector.py). The expected report for these 131,076 bytes and twelve chunk positions has manifest digest d2484a5ba1cf75a0b097ce2a25845899c12d833688c9be3044337b724d55f659. The metadata-only helper assumes one staged filename per manifest as in these examples. Only the native run reads payloads.

## Use a staged version

Complete the [staging procedure](../../scripts/fetch_cell_version.md) first, including validation of independent model and environment loader views. Keep the resulting directory private, stable, local, regular-file-only and free of other writers. Supply the original owner commitment separately as 128 lowercase hex digits. Set the following shell variables to those local inputs.

    "$CARGO_TARGET_DIR/debug/hepta-tcv1-readback" "$OWNER_COMMITMENT" "$TCV1" "$STAGE"

The [reader](src/main.rs) checks the canonical version and commitment, uses the fixed model-N and environment-N staging names, verifies every ordered chunk and whole payload with Hepta's SHA-256 implementation, and checks directory coverage. It reads complete files, including repeated physical occurrences. It does not infer the owner, current version or loader policy from a descriptor. No received programs are started.

## Interpretation

Each distinct TCM1 ID becomes an artifact ID prefixed with artifact:tcm1:. The content digest covers the exact received payload. The manifest digest covers the canonical raw TCM1 bytes. The compatibility digest identifies this readback profile, not device capability. The declared byte count is the verified payload size. A TCM1 ID also includes the Chain domain prefix, so it is distinct from the raw manifest digest.

In increasing TCM1 ID order, partition the entries into consecutive groups of at most 16. Their manifest IDs contain the SHA-256 of the entire TCV1, zero-based ordinal and group count. Construct and validate every group with the original Hepta API. The printed group summaries are observations only. Retain the complete ordered group list and the original TCV1 commitment together. A group on its own conveys no completeness or suitability. This profile does not establish availability beyond the observed read, a future snapshot, or a full DecisionCell successor. It makes no post-quantum claim.

## Bounded parallel reading

An optional fourth argument selects one through four workers. Omit it to use the original input order with a single reader. For larger counts the planner sorts physical files by decreasing declared length, with stable ties, then assigns each file to the least loaded lane. Every file is read once. All checks must finish before group construction. A worker error prevents the report from being issued. Group order depends only on the declared manifest IDs. The command does not change fetch policy, cache admission, membership or any verification rule.

Let W be the requested lane count, B the sum of the lengths, and P the largest file. The largest lane load is at most (B + (W − 1)P)/W. Consider the last file of size p assigned to that lane. Its previous load is at most the average of the loads at the time, at most (B − p)/W. Add p and use p ≤ P. If files are fewer than workers, the maximum is P directly. This bound applies to assigned bytes. Wall time also depends on scheduling, device bandwidth, local memory and per-file overhead. At most W files are open for simultaneous content checking. Each worker allocates one buffer sized to the declared chunk width of its current file.

Run the same case with each worker count and compare the complete stdout bytes. For example, in a fresh local temporary directory set OUTPUT to a new file prefix.

    for workers in 1 2 3 4; do
        "$CARGO_TARGET_DIR/debug/hepta-tcv1-readback" "$OWNER_COMMITMENT" "$TCV1" "$STAGE" "$workers" > "$OUTPUT.$workers"
        cmp "$OUTPUT.1" "$OUTPUT.$workers"
    done

The default stays at one. Measure both completion and resource consumption on the deployment host before choosing a different value.

## Frozen scalar model transfer

[stage_pen.py](stage_pen.py) exercises two local publishers, an empty receiver and an offline reopen. Obtain the [frozen PenDigits model](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26b5b860643ba82f8ce475b364257d4a92e355b2/codex-rs/hepta-neuron/fixtures/hcsn-pen-phase-v1.md) from the same Hepta checkout. The example requires the original HCSNPD01 bytes. It includes no labels, test rows or predictions.

Build the [complete-version tool](../../scripts/fetch_cell_version.md) and the readback binary above. Set BIN to the directory with trnm-cell and fetch_cell_version, READER to the absolute path of hepta-tcv1-readback and HEPTA to the Hepta checkout. Run from this directory with a private output parent.

    destination="$(mktemp -d)"
    python3 -B stage_pen.py "$BIN/trnm-cell" "$BIN/fetch_cell_version" "$READER" \
      "$HEPTA/codex-rs/hepta-neuron/fixtures/hcsn-pen-phase-v1.bin" "$destination/received.bin"

One publisher holds the 10,664-byte model. The other holds a 125-byte description of the expected host interface. The Python encoder fixes all 1,300 TCV1 bytes before native packing. In each pass the client checks both loader policies and the native reader checks both files. The final export is copied from the offline read after both publishers have exited. Its SHA-256 must equal 2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74. Use only complete successful outputs. Transport counters can vary.

The environment is a data-only description. The parent and other context values are local experiment tags. They do not establish update lineage, host installation, authority, training, scalar accuracy or portability of the original evaluator. Peer addresses are explicitly supplied. Both publishers are on the same computer.

## Readout-only update with retained parent data

[stage_pen_update.py](stage_pen_update.py) accepts the same original model, a separate test candidate and its independent SHA-256 pin. It tests data transfer only. Use a trusted locally produced HCSNPD01 candidate with unchanged first 8,704 bytes and a different 1,960-byte final layer. The candidate remains unapproved throughout.

1. Reproduce the original generation-two TMR1 from the frozen file. Repackage the unchanged original into two ordered Base fragments in a new generation-three TMR1. The readout depends on the prefix. The environment is an independent, fixed data-only host description.
2. Create generation four with the same prefix and a new final layer. Verify both consecutive direct parent roots with the native prepare-model-root command and check their canonical bytes independently. A local generation describes a file plan. Repackaging alone does not represent training.
3. Use three explicitly assigned local publishers, one per member. From an empty store, fetch generation three. Switch to generation four with the same cache and verify that exactly 1,960 payload bytes are downloaded. Count manifests and framing separately. Both model TCM1 identities change with the declared parent even though one payload is unchanged.
4. Stop all publishers and materialize generation four and then generation three without network requests. Check the native readback and compare both concatenations to independent local inputs. Export the offline candidate only after all checks.

In addition to the variables above, set CHILD to the local candidate and CHILD_SHA256 to its independently fixed lowercase hex digest. Use a new destination.

    destination="$(mktemp -d)"
    python3 -B stage_pen_update.py "$BIN/trnm-cell" "$BIN/fetch_cell_version" "$READER" \
      "$HEPTA/codex-rs/hepta-neuron/fixtures/hcsn-pen-phase-v1.bin" \
      "$CHILD" "$CHILD_SHA256" "$destination/updated.bin"

The 1,960-byte result presupposes a receiver already holding the split parent. A receiver with only the monolithic original must separately acquire or prepare the split representation. The operator supplies all three versions locally. Version metadata distribution, publisher identity, numerical validity of changed weights, training benefit, default selection and rollback rights are outside this exercise. Reopening the previous data does not rewind an owner decision.
