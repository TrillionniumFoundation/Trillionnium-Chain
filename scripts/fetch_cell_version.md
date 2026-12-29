# Fetch a complete declared Cell version into private staging

The standalone local client reads a TCV1 containing an existing TMR1, a TCD1 environment and all TCM1 descriptors. It verifies the two loader views and the version commitment supplied by the operator. Under one finite reservation, the native `fetch_complete_version` path checks every manifest and every ordered payload in the cache. A second local pass writes each member with `fetch_cell_to_file`, with no peers or response allowance. This path never imports, runs or installs a downloaded environment.

## Build and run the positive example

Start at the repository root with the project toolchain. Use a fresh native Cargo target for just the named library and CLI. The helper uses the library's existing serde dependencies. Each dependency glob should expand to exactly one rlib.

```sh
set -eu
export CARGO_TARGET_DIR="$(mktemp -d)"
cargo build --locked --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --lib --bin trnm-cell
b="$CARGO_TARGET_DIR/debug"
rustc --edition=2021 -D warnings -L dependency="$b/deps" \
  --extern trnm_data_availability="$b/libtrnm_data_availability.rlib" \
  --extern serde="$(realpath "$b"/deps/libserde-*.rlib)" \
  --extern serde_json="$(realpath "$b"/deps/libserde_json-*.rlib)" \
  scripts/fetch_cell_version.rs -o "$b/fetch_cell_version"
python3 -B scripts/check_fetch_cell_version.py --tool "$b/fetch_cell_version" --cell "$b/trnm-cell"
```

The Python standard-library check creates the independent complete-version vector in a temporary directory. Two partial loopback sources serve four files with twelve positions. It checks each file against the original bytes, stops both sources and reopens the complete version without peers. The check includes an executable example of constructing the plan from the independently fixed vector.

## Inputs and output

```sh
fetch_cell_version PLAN.json VERSION.tcv STORE NEW_STAGE [LOOPBACK_IP:PORT ...]
```

Supply the plan independently of serving peers. Treat the plan, local paths, binary and private staging parent as trusted. Keep a single writer to the cache and stage. The plan is a JSON object of at most 65,536 bytes. Use integer limits in bytes, counts or milliseconds. All fields are required.

| Field | Value |
| --- | --- |
| `commitment_sha512` | 128 hex digits for the canonical TCV1 commitment |
| `model_root` | TMR1 ID, 64 hex digits |
| `model`, `environment` | Two independent loader views described below |
| `cache_max_bytes`, `cache_max_chunks`, `cache_max_manifests`, `cache_max_db_bytes` | Persistent TCL4 cache caps, identical on reopen |
| `max_connections`, `max_requests`, `max_requests_per_connection`, `max_response_bytes` | Aggregate connection, frame, per-connection frame and received application-response caps |
| `overall_ms`, `request_ms` | Overall deadline of 10–900000 ms and native request deadline of 10–30000 ms within the overall deadline |

Each view contains `family`, the 64-hex fields `base`, `parent`, `tokenizer`, `layout`, `runtime`, `closure`, `loader_profile`, a positive `loader_generation`, a nonempty `required_roles` array, and positive `max_bytes` and `max_chunks` caps. Model roles come from `base`, `tokenizer`, `preprocessor`, `adapter`, `router`, `configuration`. Environment files must have role `configuration`. The model runtime must equal the environment closure ID. Use at most eight explicitly configured numeric loopback endpoints serving `persistent-rarest-v3`. Omitting endpoints forces a zero network allowance.

On success stdout is a single JSON object with the verified IDs, manifest and payload totals, transfer counters and per-file metadata. The stage must be absent. Members are named `model-0`, `environment-0`, and so on in canonical closure order. Declared paths are reported as data. Ignore and discard the entire private stage on any error, even if some files exist. The command provides no atomic installation or publication. A failed acquisition may leave reusable cached objects. A successful read establishes one observation of declared bytes. Host dependencies, safe parsing, choice of release, physical retention, authorization and payment are separate decisions.

Cache limits constrain logical objects and the main database image. Allow additional space for SQLite side files, temporary I/O and all output files. Deadlines are cooperative. Transfer counters exclude request and TCP/IP bytes. A positive rejected-response count can include requests to an uninformed source in a disjoint layout.
