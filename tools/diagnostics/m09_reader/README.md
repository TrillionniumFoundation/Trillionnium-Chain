# Ordinary M09 reader projection

These offline research tools construct a separate M09 source tree from Chain commits `660e56ddb933c9a30740599d86ea932d07dc6f5e` and `4951454836c9330acec7e2984802baefb2d41f34`. The 219-file baseline retains its own manifest, crate root and existing test modules. The projection changes eight source files and adds 26. It contains the peer, storage and version-content module closure used by the selected V3 reader. Source regeneration is deterministic for those two exact inputs.

The projection follows the ordinary build of the donor. It keeps the plain operation expressions in place of optional observation macros, including one batch call inside two wrappers. The two scope-only statements have no ordinary operation. The source check is specialized to these exact versions. A private `#[cfg(test)]` helper forwards the old three-argument test call to the reader's four-argument method using the same additional argument as the donor's unit caller. The production signature and the original caller remain intact.

## Use

Python 3.11 or later and Git are required to generate the delta. The checkout must already have the two trees and applicable source objects. Run the project preflight first. Set `CHAIN` to the pinned baseline checkout, `TOOLS` to this directory and `OUT` to a new private directory outside the repository. Use absolute paths.

```sh
set -eu
umask 077
(cd "$CHAIN" && bash scripts/project-preflight.sh)
mkdir "$OUT"
python3 -ISBO "$TOOLS/test_reader.py" -v
python3 -ISBO "$TOOLS/project_m09.py" --delta "$CHAIN" "$OUT/delta" > "$OUT/projection.json"
python3 -ISBO "$TOOLS/project_m09.py" --delta --check "$CHAIN" "$OUT/delta" | cmp - "$OUT/projection.json"
base="$CHAIN/trillionnium/crates/trnm-data-availability"
python3 -ISBO "$TOOLS/restore_m09.py" "$base" "$OUT/delta" "$OUT/reader" > "$OUT/reader.json"
python3 -ISBO "$TOOLS/project_m09.py" --check "$CHAIN" "$OUT/reader" | cmp - "$OUT/projection.json"
```

A second machine with just the ordinary baseline crate and the 34-file delta can run `restore_m09.py` and repeat that command with `--check` before its arguments. No donor Git store is needed for that operation. Restoration checks the complete baseline, delta and output indices. Files in the new tree are private copies, with regular source and executable modes normalized to 0644 and 0755 in an owner-only directory. Byte counts exclude path, directory and transport overhead.

| Input or output | Files | Bytes | Canonical index SHA-256 |
|---|---:|---:|---|
| Baseline | 219 | 4,236,590 | `807b2d43504739da9833d37d415a204a111efc24621ce0732f5c1184151a388b` |
| Sparse delta | 34 | 459,807 | `2e552d9c1a9f630b8f72c071c7057cafcac589512b0edc452bae2695cfe4b6ea` |
| Reconstructed | 245 | 4,536,569 | `95ba62ee1bfbc39a74eaf211df0814b54f7d7764ec188a2352716486bcf6f589` |

Each index maps relative paths to the Git-style mode string and the SHA-256 of the file bytes. It uses compact sorted-key JSON with no trailing newline. Compilation needs the corresponding sibling crates in a separate development workspace. The tools do not change the checkout, switch on a production feature, qualify a release or grant any authority. The tests in this directory cover the Python tools only.
