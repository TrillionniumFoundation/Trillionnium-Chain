# Explicit Cell window and bounded pack examples

These ordinary examples exercise two separate opt-in APIs in
`trnm-data-availability`. They do not change the existing pack caller, choose
CURRENT, authorize FinalUse, grant release eligibility or activate production.
The sole development plan remains
`docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md` at the repository
root. This file documents API semantics and positive fixtures.

## Selected Q4/Q8 window

`cell::quantized_window_selected_memo_v1` is the versioned research namespace
used by the measured five-window fixture. `CellStoreV1` remains borrowed; the
verified encoded-byte memo exists only inside one existing selected owner guard,
with the selected version, full manifest metadata and quantization ABI bound.
It cannot survive the guard or become authorization for another use. A hit is
still charged against the original logical window, output and byte budgets.
The memo stores complete verified encoded chunks, never decoded groups. Each
window continues its own group decoding. Outputs are published only after the
complete original selected guard has returned successfully.

The retained isolated execution measured 10 logical chunk reservations / 50,064
reserved bytes, four Store backend reads / 16,784 bytes, four misses, six hits
and 16,784 retained Vec-capacity bytes. The independent standard-library
reference checked 27,296 returned F32 values byte-for-byte with zero error and
153 checks. These counts describe one fixed synthetic grid roundtrip, not model
quality, a large-model benchmark, disk I/O, saturation throughput or a causal
wall-time speedup. The committed combined source must be verified separately.

## Explicit 16-KiB pack API

`CellStoreV1::pack_file_batched_16k_until(path, context, deadline)` keeps the old
`pack_file` unchanged. It groups at most eight consecutive 16-KiB chunks in a
128-KiB staging buffer and calls the original batch writer and manifest writer.
It adds no SQL implementation, writer, cache-hit shortcut or automatic retry.
The caller supplies an absolute cooperative deadline at most 60 seconds away;
the original writer still uses its remaining-time/five-second limit, writer
permit, FULL mode, quota and post-commit sidecar checks.

For the same stable file bytes and context, successful packing has the same
complete TCM1, manifest ID and logical content as old 16-KiB packing. Failure
prefixes, intermediate visibility and availability are not equivalent. Earlier
batches can remain after an error; COMMIT can succeed before a sidecar check
returns an error. An error does not prove that nothing committed. This is not a
whole-file transaction. A timed sample in one fixed legacy-then-batch order is
descriptive only.

The three positive inputs contain 11 chunk references and three manifests per
arm. The source-derived successful helper calls are 11 single-chunk calls versus
four batch calls, plus three manifest calls in each arm: 14 versus seven total
writer-helper calls. There are still 11 logical chunk payload rows and three
manifest rows. These are not measured SQL statement or physical fsync counts.

The separate isolated run `1a26ed00ee5-10ced-12e51` completed metadata, build,
positive fixture and reference with authoritative exit zero. The three files
totaled 147,530 bytes; all complete TCM1/IDs and six restored files matched,
and the reference passed 76 checks. Each cache had 149,106 logical bytes.
That run is evidence for its fixed source/ELF and input, not a completed check
of the future combined integration commit.

## Coupled size limits

The explicit pack method retains the original 16,384-chunk per-Cell bound.
At fixed 16 KiB this means at most 256 MiB per Cell. It does not relax the old
Cell bound, change old chunk-size selection or become a large-model default.

The complete-release V2 plan and QW plan independently enforce a 16-GiB byte cap
and 4,096 chunk references over the full canonical TCV manifest union, including
model and environment. They sum each manifest's size and chunks.len(); this is
not the cache's count of distinct chunk digests. If every referenced chunk is
at most 16 KiB, the complete release is therefore at most 64 MiB, including
environment payload. Partial final chunks reduce that amount. Splitting files,
reusing a digest, or issuing multiple windows does not avoid those aggregate
bounds. Mixed chunk sizes require the actual summed reference/byte accounting.

Window acceptance proves the requested encoded chunks and their relation to
the declared layout. It does not prove unread payload availability, the old
whole-file SHA relation, full runtime closure or the strong S3 full-closure
readback contract.

## Ordinary positive commands

After the unchanged preflight, a complete exact-source build environment may
use the original Cargo.lock and default features to build only the two examples:

```sh
cargo metadata --offline --locked --format-version 1 --manifest-path trillionnium/Cargo.toml
cargo build --offline --locked --release -j1 --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --example quantized_window_selected_memo_positive_v1 --example store_pack_batched_16k_positive_v1
```

Use an already existing private absolute parent and fresh child names. The
normal inputs for the pack fixture are deterministic, and can be created with
standard-library Python in a new directory:

```python
from pathlib import Path
import hashlib

root = Path("/absolute/private/store-positive-inputs")
root.mkdir(mode=0o700)
cases = [
    ("tail-37.bin", 37, 11, "ef290f57aa5a7afd640cf7da88a4fa9ec6f65e01625d2b53b22fd312a56258ec"),
    ("one-chunk-16384.bin", 16384, 29, "f8e1226745f870c1a98bbaba5d2cc8f44aa9a637d6c7c78c1294a3643b18d02c"),
    ("batch-tail-131109.bin", 131109, 47, "736861d453df6ca1fbab6e689d7bc0649fda4c51ddc4e241467b5aced9718347"),
]
for name, size, seed, expected in cases:
    data = bytes((17*i + 29*(i >> 8) + 53*(i >> 16) + seed) % 256 for i in range(size))
    assert hashlib.sha256(data).hexdigest() == expected
    with (root / name).open("xb") as stream:
        stream.write(data)
```

Run the built example files once under the chosen bounded outer owner. Substitute
the actual target directory and new absolute result directories in these argv:

```sh
/absolute/target/release/examples/quantized_window_selected_memo_positive_v1 --out /absolute/private/qw-positive
python3 -B formal/cell-window-store-positive-v1/check_selected_memo_positive_v1.py --fixture /absolute/private/qw-positive --out /absolute/private/qw-reference.json
/absolute/target/release/examples/store_pack_batched_16k_positive_v1 --inputs /absolute/private/store-positive-inputs --out /absolute/private/store-positive
python3 -B formal/cell-window-store-positive-v1/check_store_pack_batched_16k_positive_v1.py --fixture /absolute/private/store-positive --out /absolute/private/store-reference.json
```

The pack fixture shares one internal 30-second cooperative deadline between
both fresh caches. Closing and reopening a cache in the same process is not an
independent crash/recovery domain. Retain partial artifacts and original
stdout/stderr on refusal; do not retry an uncertain side effect automatically.
An inner success JSON requires the real outer terminal status, complete capture,
source/tool guards and exact input/output identities before accepting a run.

These commands are a positive selected-component check only. Exact committed
graph/locks, retained tests, strict Clippy, formatting, ordinary source-integrity
checks, Markdown links and required head/merge CI remain the full AGENTS
obligations. No old execution or seven source-only checks waive them. No B09,
B12, Node, model-usefulness, whole-chain PQ or production qualification closes
because these APIs or examples are added.
