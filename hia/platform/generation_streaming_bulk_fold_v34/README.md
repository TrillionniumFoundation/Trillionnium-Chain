# Streaming generation bulk fold V34

This HIA component applies checked bulk copies to the retained streaming
generation fold. It keeps the original 4,096-record and 8,192-operation
domain, 46 private banks, event codec, record layout and complete state
comparison. Its public static entry is `trnm_g34_fold_step`.

## Exact derivation

[authoring/generate.py](authoring/generate.py) checks the published V32 fold
and its complete import selection. It renames the fold's 16 owned helper
functions into the `g34f_` namespace, replaces six owned `cp_copy` calls and
34 owned `cp_wout` calls with the
[checked-copy helpers](../checked_bulk_copy_v34/README.md), and retains every
imported reducer's original source. The source hashes and transformation
counts are recorded in [derivation.json](derivation.json).
The producer also pins the complete composed source and Core. This binds
the selected imported function bodies in addition to their import names.

The V32 fold keeps its existing source and entry. Original scalar operations
inside imported reducers are preserved. The checked-copy component requires
distinct buffer owners; the original same-owner `cp_wcopy` operation is
unchanged. The stored journal and wire domains retain their original format.

```sh
python -B hia/platform/generation_streaming_bulk_fold_v34/authoring/generate.py \
  --reference-root . --check
python -B -m unittest hia.tests.test_generation_streaming_bulk_fold_v34
```

## Native archive and qualification

[build_static.py](build_static.py) admits the exact derivation and registered
imports, compiles with the pinned Direct or Selfhost backend, and emits one
deterministic archive. The normalized object exports only
`trnm_g34_fold_step`. Its archive contains that exact object and no SQLite
implementation. Selfhost requires an explicit compiler path and SHA256.

[qualify_static.py](qualify_static.py) constructs fresh original and V34 static
objects. It links a small typed C caller to each archive and independently
reads the complete native text, every relocation, and the caller's actual
target. It independently replays normalization from the actual raw object,
checks the sole archive member, and binds dynamic public entries to their
static definitions. Altered body bytes, entry addresses, call targets,
normalized objects and `STT_NOTYPE` dynamic-entry redirections must be
rejected as data before execution.

The native comparison executes all six original capacity fixtures: 0, 1,
180, 181, 512 and 4,096 records. Each comparison checks all 49,283,072 bytes of
state and private banks, every domain observation and the source/image
interval. It also runs the unchanged V32 prepare complete-state controls
with each fold, including all 31 private-state rejection cases, equivalent
record permutations and the legal suffix appended after COMMIT.

```sh
python -B -m hia.platform.generation_streaming_bulk_fold_v34.qualify_static \
  --backend direct --output /absolute/fresh/output
```

For Selfhost, use `--backend selfhost --compiler /absolute/E3.elf` together
with `--compiler-sha256` and the exact pinned compiler digest. The output
directory must be fresh and support native shared-library loading.

The [public CI runner](../../../scripts/ci/run_generation_streaming_bulk_fold_v34.py)
loads the exact versioned producer receipt, verifies the current source and
pinned compiler intervals, and executes both backends in fresh directories.
Its workflow retains failed observations as well as successful ones. It does
not execute or claim the independent M12, Node or post-quantum provider suites.

The earlier scoped native development comparison matched every complete
state in both backends. At the full 4,096-record fixture, observed driver
time fell from 72.70 to 14.38 seconds for Direct and from 72.79 to 12.42
seconds for Selfhost. The 180-record Selfhost observation was slower
(0.347 to 0.399 seconds); the complete observations are retained. These are
individual fixture observations, with no Node throughput claim.

The subsequent static-archive development run also passed in each backend:
131,036 native calls, all six complete-state fixtures, all 31 original
private-state controls with both folds, and exact linked-object readback.
The original and candidate images and source intervals stayed unchanged.

This version supplies an independently named fold and native static
qualification. Cargo feature selection, actual M12 and Node linkage,
cross-target behavior, service performance and default activation require
their own consumer results. The migration inventory keeps full Node
integration, original Rust retirement and production activation false.
