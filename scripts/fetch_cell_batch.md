# Forecast and fetch a small, pinned, multi-block Cell batch

This local development drill uses existing TCM1 files, a trusted operator plan, the public CellStoreV1 reader and the normal trnm-cell fetch path. It can reuse a cache with only some of the required blocks. It opens temporary IPv4 loopback listeners on specified local source caches, with finite connection and application-response limits. It has no external endpoint argument, directory service, signing operation, execution path, selection, payment, or custody authority.

Build the standalone probe against the same library as the CLI. Start at the
repository root with the project toolchain, lockfile and an isolated Cargo
target directory. Use a native (non-cross) build.

```sh
set -eu
bash scripts/project-preflight.sh
export CARGO_TARGET_DIR="$(mktemp -d)"
cargo build --locked --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --lib --bin trnm-cell
build="$CARGO_TARGET_DIR/debug"
rustc --edition=2021 -L dependency="$build/deps" \
  --extern trnm_data_availability="$build/libtrnm_data_availability.rlib" \
  scripts/cell_fetch_cost.rs -o "$build/cell_fetch_cost"
python3 -B scripts/check_fetch_cell_batch.py "$build/trnm-cell" "$build/cell_fetch_cost"
```

The self-test uses four ordered positions per member, including repeated positions in the first member. A bounded initial request obtains one block and the manifest, then stops without publishing a file. The next batch starts from that cache. It verifies both completed files and the predicted charges. An additional offline batch with zero traffic allowance reopens both.

## Cost probe

```sh
cell_fetch_cost STORE_OR_DASH MANIFEST_ID TCM1_FILE [MANIFEST_ID TCM1_FILE ...]
```

Use `-` for an empty store. Up to 64 pairs and 65,536 ordered positions in total are supported. The probe opens an existing store in read-only mode and validates every supplied wire against its ID. For each distinct payload hash it reads the actual cached content through CellStoreV1::chunk. It prints one JSON line per requested member in order, assuming that earlier members have completed and their cache rows remain available. A complete cache hit still requires local verification. The tool reports the number of cached and missing positions separately from the number of missing distinct chunk objects.

For one ordered single-request-v1 member let U be the set of missing chunk identities and I be 1 when its manifest is absent or 0 otherwise. Let N be the sum of the byte lengths of U, and W the canonical TCM1 wire length. With one complete participating donor per member and a successful serial read, the exact connection count is C = |U| + I, transferred payload is N, and application responses are N + I W + 9 C bytes. The forecast logical growth N + I W + 32 C assumes missing rows really are absent and there is no eviction or concurrent modification. It excludes pages, WAL, file output and temporary storage. These formulas cover repeated positions and reuse between different contextual manifests. They do not charge request bytes, IP or TCP traffic.

## Fetch batch

Use only trusted local paths, a private scratch directory, immutable donors, a single receiver writer, independent owner pins and an existing empty output directory. Python 3.10+ needs only the standard library. The plan is a JSON file of at most 1 MiB. All paths are local to the caller. A request names the independently trusted TCM1 ID, its canonical wire file and a zero-based index into `sources`. Obtain the wire from the trusted publisher with `trnm-cell manifest --store STORE --manifest ID --output FILE`. The source mapping is explicit and does not establish reachability or independent operation.

```json
{
  "sources": ["provider-0.db", "provider-1.db"],
  "requests": [
    {"manifest": "REPLACE_WITH_THE_64_HEX_ID", "wire": "a.tcm", "source": 0},
    {"manifest": "REPLACE_WITH_THE_OTHER_ID", "wire": "b.tcm", "source": 1}
  ],
  "cache": {
    "cache_max_bytes": 1048576,
    "cache_max_chunks": 64,
    "cache_max_manifests": 16,
    "cache_max_db_bytes": 8388608
  },
  "limits": {"connections": 50, "responses": 1048576}
}
```

```sh
python3 -B scripts/fetch_cell_batch.py --cell /path/to/trnm-cell \
  --probe /path/to/cell_fetch_cost --plan plan.json \
  --store receiver.db --output-directory empty-output
```

The command compares the aggregate forecast to the two explicit limits before starting providers. Each donor and each member have their own derived limits. Existing receiver cache limits must match. All CLI timeouts remain finite. Providers are started before the first read and live at most 900 seconds, so choose smaller batches for slower machines. Output names are member-0, member-1 and so on. The tool checks native reader and server accounting and the final length and digest of each materialized member. A failed command stops the batch. It does not roll back validated cache rows or earlier files, retry transfers, or provide atomic publication of a release. A later explicit plan can reuse verified rows. There is no inference from labels, filesystem timestamps, or a manifest alone that an entire version is available. Independently run the appropriate TMR1 or TMA1 and application-level readers before considering a complete data read. Keep the owner manifest list, file layout, required model context and any live authorization outside this transport step.
