# Local single-chunk TCM1 index

The helper gives an already verified local cache an additional way to serve a particular chunk through the existing `trnm-cell fetch` interface. A parent with 20 chunks can expose 20 one-chunk manifests while keeping its original payload rows. A recipient can then fetch just one of the chunks from a known holder. A whole-parent request remains useful for sequential access.

Use a disposable research cache on a trusted local filesystem, with exclusive access while indexing. The caller supplies previously verified parent IDs and the four existing TCL4 limits. The helper opens the normal CellStore writer and adds metadata. It starts no network service. It does not modify parent manifests, chunks, quota settings, model roots or version commitments.

## Build and smoke test

Build the release trnm-cell binary and its data availability library with the repository lockfile. Set DEPS to the resulting release/deps directory containing one matching rlib and CELL to the binary. The checker imports the adjacent fetch_cell_batch.py and uses cell_fetch_cost for the response budget. Run these commands from the repository root with Python 3.11 or later and local loopback support.

```sh
set -eu
out=$(mktemp -d)
lib=$(realpath "$DEPS"/libtrnm_data_availability-*.rlib)
for name in cell_chunk_index cell_fetch_cost; do
  rustc --edition=2021 -C opt-level=2 -L dependency="$DEPS" \
    --extern trnm_data_availability="$lib" \
    "scripts/$name.rs" -o "$out/$name"
done
python3 -B scripts/check_cell_chunk_index.py --cell "$CELL" \
  --tool "$out/cell_chunk_index" --probe "$out/cell_fetch_cost"
```

The test uses three input positions with a duplicate 16 KiB block and a 19-byte tail. Two distinct children suffice to reconstruct all 32,787 bytes. The second indexing pass must add no rows. The two new fetches transfer 16,403 payload bytes over four single-request connections. The checker creates its own temporary stores and does not contact external hosts.

## Local operation

```sh
"$out/cell_chunk_index" "$DB" "$MAX_LOGICAL" "$MAX_CHUNKS" \
  "$MAX_MANIFESTS" "$MAX_DB" "$PARENT_ID"
```

Specify 1–64 parent IDs, with a maximum of 4,096 parent positions per invocation. Repeated IDs and positions count toward that limit. The first output line is a JSON object with the number of positions, new manifests, logical byte growth and resulting cache totals. The remaining lines contain the parent ID, zero-based position and derived ID in input order. Equal blocks with equal context and chunk size map to one child. A one-chunk original already has the required ID.

The process verifies each parent in full before registration. It retains the entire context and chunk size, uses the selected chunk length and digest as the new payload identity, then decodes and checks the canonical child against the source. It checks aggregate logical headroom and row count before writing. For a family name of f bytes, a one-chunk TCM1 uses 249+f bytes, plus a 32-byte key. The native store still enforces its independent main file and WAL limits. Each put is a separate transaction. An interrupted invocation may leave a prefix of committed manifests and may be rerun. Output is printed after the final accounting check.

A recipient must independently derive the child from its pinned original bytes or verify the resulting chunk against the expected position, length and digest in the trusted parent. The printed mapping alone cannot establish a relationship to a particular TCV1. Only a full ordered verification can satisfy a full-parent read. The index cannot expose selected byte ranges inside a chunk without additional representation. A one-chunk manifest provides no execution, selection, custody or payment authority.
