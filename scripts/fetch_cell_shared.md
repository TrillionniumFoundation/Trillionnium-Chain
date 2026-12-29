# Local multi-block TMR1 acquisition with one CellStore writer

This optional research adapter handles one operator-pinned TMR1 and a finite batch of TCM1 members, with explicit local source assignments. It uses the existing cost probe to read actual cached blocks, a private writer process to call the normal serial fetch path with one open CellStore, and a separate unmodified trnm-cell process for final offline model-root validation. The coordinator checks all staged files and only then publishes the directory. The tool confers no selection, installation, use, payment, history or custody authority.

Use trusted executables, input files and local paths on one machine with a single writer. Each assigned source must be able to serve that entire member. Discovery, automatic failover, concurrent cache mutation and remote transport are outside this profile. The caller supplies the complete owner declarations, loader expectations and all required independent pins. Treat the resulting files as data. A TMR1 byte plan does not replace tensor contracts, numerical qualification or current owner permission.

## Build and test

Use Python 3.10+ and the Rust toolchain for this checkout. Build the helpers with the same rustc, profile and data-availability library as the CLI. The commands below assume a fresh, isolated Cargo target and a dependency directory containing exactly one matching library. They leave the crate tree and Cargo.lock unchanged.

```bash
set -eu
bash scripts/project-preflight.sh
export CARGO_TARGET_DIR="$(mktemp -d)"
cargo build --locked --manifest-path trillionnium/Cargo.toml --release \
  -p trnm-data-availability --bin trnm-cell
bin="$CARGO_TARGET_DIR/release"
deps="$bin/deps"
set -- "$deps"/libtrnm_data_availability-*.rlib
test "$#" = 1 && test -f "$1"
for item in cell_fetch_cost cell_shared_writer; do
  rustc --edition=2021 -C opt-level=3 -C debuginfo=0 -L dependency="$deps" \
    --extern trnm_data_availability="$1" "scripts/$item.rs" -o "$bin/$item"
done
python3 -B scripts/check_fetch_cell_shared.py \
  "$bin/trnm-cell" "$bin/cell_fetch_cost" "$bin/cell_shared_writer"
```

The check generates two versions, each containing two members on separate local donors. It deliberately lists requests in reverse order. The coordinator uses the canonical TCD1 file order for prediction, transfer and published files. A cold read uses six connections. Updating one of four positions while changing the manifest contexts uses three. An offline invocation with no sources uses zero. Every final TMR1 check is offline.

## Owner inputs

The plan is a trusted local JSON file of at most 1 MiB. Replace the example labels with the operator's independently verified lower-case hex digests. Supply local binary TCM1 wires exported with `trnm-cell manifest --store ... --manifest ... --output ...`. Paths are interpreted relative to the process working directory. Keep input files immutable and outside the new output directory.

```json
{
  "pins": {
    "family": "local-example",
    "base": "BASE_ID",
    "parent": "PARENT_ID",
    "tokenizer": "TOKENIZER_ID",
    "layout": "LAYOUT_ID",
    "runtime": "RUNTIME_ID",
    "model_root": "TMR1_ID",
    "closure": "TCD1_ID",
    "loader_profile": "LOADER_PROFILE",
    "loader_generation": 2,
    "required_roles": ["base", "configuration"]
  },
  "cache": {
    "cache_max_bytes": 1048576,
    "cache_max_chunks": 64,
    "cache_max_manifests": 8,
    "cache_max_db_bytes": 8388608
  },
  "limits": {
    "max_bytes": 262144,
    "max_chunks": 16,
    "connections": 18,
    "responses": 270000,
    "overall_ms": 60000
  },
  "sources": ["first.db", "second.db"],
  "requests": [
    {"manifest": "FIRST_TCM1_ID", "wire": "first.tcm", "source": 0},
    {"manifest": "SECOND_TCM1_ID", "wire": "second.tcm", "source": 1}
  ]
}
```

The pins statically bind the TMR1 and its embedded TCD1 and TCR1. Every closure file must have exactly one request. Use at most 64 requests and 64 sources, with 65,536 ordered chunk positions in total. Each `source` is a zero-based local donor index or `null` for an already complete cache member. For an offline reopening specify an empty source list, only null assignments, and zero connection and response allowances. Existing cache limits must match. `max_bytes` and `max_chunks` cover the full declared release including reused positions. Connection and response budgets cover successful single-request-v1 transfers across the batch. They exclude TCP/IP framing and outbound request bytes. See fetch_cell_batch.md for details on the wire charges.

```bash
python3 -B scripts/fetch_cell_shared.py \
  --cell "$bin/trnm-cell" --probe "$bin/cell_fetch_cost" \
  --writer "$bin/cell_shared_writer" --store receiver.db \
  --plan plan.json --model-root-file model.tmr --output-directory new-result
```

The Rust writer is internal to this coordinator. It requires matching TCM1 IDs, file lengths, content digests, release context, expected roles and aggregate declared limits before fetching. It reads each member through the public ordered fetch API. Per-member connection and response allowances come from the fresh probe. The writer emits diagnostics only. The Python coordinator checks all completed donor reports and the size and SHA256 of each resulting file, then starts the independent native fetch-model-root process with an empty peer list and zero permitted response bytes. It verifies the exact marker, zero traffic, data coverage and both authority flags. It stages and renames an absent directory containing model.tmr and member-0 through member-(N-1), never interpreting a release name as a local output path.

Provide a private single-writer output parent directory and enough space for all materialized files plus caches, temporary files and journals. A local rename does not provide crash durability across machines. Budgets and timeouts are finite. The shared overall deadline is checked between steps and before publication. Local I/O, the separate cost probe and server startup or cleanup can overrun the wall-clock target. Use `overall_ms` in the range 10 through 900000. Any mismatch aborts the batch. Already retained verified cache rows can remain for a later invocation. There is no automatic retry.
