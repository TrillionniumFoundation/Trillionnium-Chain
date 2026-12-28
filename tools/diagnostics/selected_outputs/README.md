# Selected Cell output and withdrawal controls

These Linux integration tests use two F32 weights, a fixed input and the existing development registry. They exercise the real sealed model descriptor, the environment descriptor, the registry reader and the original withdrawal transaction. Production activation, final use and consensus authority stay disabled.

## What changes

The current-source target publishes A, evaluates the verified file, publishes B, drops the writer, opens B with a new owner and evaluates the sealed file again. The input is (4, 1). Only the two-element fixture header is supported. Assertions cover both selected commitments, exact file lengths, payloads, typed base file, head succession and operation accounting.

| Case | Environment suffix | First weight | Second weight | Expected scalar |
| --- | --- | --- | --- | --- |
| Initial | 0 | 1.25 | -2 | 3 |
| Environment only | 1 | 1.25 | -2 | 3 |
| Weight only | 0 | 2.5 | -2 | 8 |
| Both | 1 | 2.5 | -2 | 8 |

The registry artifact generation advances to two. The Cell model and environment generation numbers stay fixed. A and B have distinct artifact IDs. Each row for B uses a new pair and a fresh directory. The model file is read from the verified sealed bundle. The environment is checked for exact bytes and is never executed.

The durable target additionally publishes both selections under the same dataset. It invokes the original service transaction, retries after a restart and checks both artifact IDs in the reopened registry and an independent reader. The one-artifact case still checks its own original operation, accounting and persisted record.

## Reproduction scope

Use the separate current-source integration manifest in a staged pair of source trees. Historical observations in the integration directories predate the changed test files. Their source IDs, lockfiles and pass counts apply to their original inputs only.

The development check uses the following inputs.

* Chain base `660e56ddb933c9a30740599d86ea932d07dc6f5e` with a 34-file M09 adaptation of `4951454836c9330acec7e2984802baefb2d41f34`. The 245-file projection SHA-256 is `95ba62ee1bfbc39a74eaf211df0814b54f7d7764ec188a2352716486bcf6f589`. The integration tests are separate from that projection.
* Hepta base `a09f6a410113eea200c5d4651d1c61d8dc7e0fea` with the selected learning-artifact changes at `ed09c45b3ad5c20c489be452b21d6a8b6a81eab0` for the durable target. The baseline learning-artifact package builds the current-source target only among the two listed below.
* Rust 1.96.0 and the rebuilt 144-record integration lock with SHA-256 `74c886c1ae10312f31f8113669fc9c7707d8deae63015c0a91c8e79550906378`. Both repository workspace locks stayed unchanged. The 142-record historical integration lock is a different input.

### Create an independent projection

The tool reads the clean 219-file base data-availability crate and 53 ordinary Git objects from the donor repository using the exact donor commit. Both must be present locally. It uses neither the donor working files nor hosted services. Run from the Chain root, with a writable private temporary directory and a local Hepta repository containing the two source snapshots. The example assumes the donor objects are available in the same Chain repository.

```sh
set -eu
umask 077
bash scripts/project-preflight.sh
root=$(mktemp -d)
chain="$root/Trillionnium-Chain"
hepta="$root/hepta-private-ci"
mkdir "$chain" "$hepta"
here=$PWD
git archive 660e56ddb933c9a30740599d86ea932d07dc6f5e > "$root/base.tar"
tar -xf "$root/base.tar" -C "$chain"
python3 -ISBO tools/diagnostics/selected_outputs/stage.py "$chain" "$here" "$root/inputs"
cp -R "$root/inputs/." "$chain/"
git -C ../hepta-private-ci archive a09f6a410113eea200c5d4651d1c61d8dc7e0fea > "$root/hepta.tar"
tar -xf "$root/hepta.tar" -C "$hepta"
git -C ../hepta-private-ci archive ed09c45b3ad5c20c489be452b21d6a8b6a81eab0 codex-rs/hepta-learning-artifacts > "$root/owner.tar"
tar -xf "$root/owner.tar" -C "$hepta"
cd "$chain"
```

The native verification used read-only mounts of the matching paths and a prepared offline Cargo cache. The archive commands illustrate a full checkout layout. They depend on having both histories, all blobs and workspace dependencies. The tool itself stages only the 264 required Chain reader and profile files. No private implementation, model or test dataset is packaged. Run on a disposable copy. Retain the original repositories and their locks.

Of the 34 selected M09 paths, 27 use exact donor bytes. Seven apply explicit compatibility edits to the module list, read and write loops, deadline calls and peer setup. The local comparison replaces eight base files and adds 26. All 211 other base files stay unchanged. The profile edits regenerate the separate manifest and lock and extend three integration test sources. The JSON recipes record zero-based half-open input line ranges, replacements and SHA-256 values. The complete 264-entry output digest is `8652c418ea466b063575987627444fa668c944a6df9c2053b419363dda1576fc`. File identity covers path, mode and content.

### Run exactly the two new tests

Keep dependency sets separate.

```sh
manifest=integrations/hepta-selected-cell-current-source-v1/Cargo.toml
cargo +1.96.0 test --offline --locked --manifest-path "$manifest" --test current_source -- two_published_versions_reopen_and_evaluate_their_sealed_weight_files --exact --test-threads=1
cargo +1.96.0 test --offline --locked --manifest-path "$manifest" --test durable_revocation -- two_releases_from_one_dataset_persist_the_same_withdrawal --exact --test-threads=1
```

The scalar is a deterministic loading control. No learning benefit, live process hot swap, network-wide withdrawal, release qualification or commercial model interoperability follows from this fixture.
