# Passive copy of a public two-version release between two machines

**Two machines under one operator successfully exchanged the immutable data for a complete pinned lineage.** The destination loaded the same parent and child using four slots including two parity slots, four systematic slots and all six slots. A second run after file synchronization and process exit returned identical content receipts. The destination's first attempt to put its disposable SQLite cache on ordinary disk failed with `CacheWriterBusy`. Both successful runs used tmpfs for that cache.

This is a static file transfer through the operator's existing job channel. No node listener, public connection, live peer negotiation, independent custodian, production key or monetary transfer between hosts is involved. It tests a portable data copy. It grants no CPV4 rights, FinalUse, provider identity, fresh chain-height attestation or additional paid retention.

## What crossed the boundary

The source used public candidate `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`. The destination ran the existing release build of M09 on the separate public snapshot `984ab6ad177ad2cdf275f7890b427a0ae957b1a1`. The matching result covers this exact material and build pair. The two projects were not assumed byte-identical. The carrier is an ordinary lab file envelope, outside the protocol.

On the source, [sender.py](sender.py) compiles the public [catalog driver](../cell_v10b_catalog_handoff/catalog.rs) with the additional experiment action in [emit.rs](emit.rs). It launches a **new** 87-Task development fixture through height 20. Both TCA3 roots and all six slots for all 13 canonical chunks are admitted. After removing the seeds, a new process opens CRP1, replays the funded native effects without staging, restores the lineage and reads the actual provider bytes. Its complete aggregate check and pinned tip agree with the first generation of [the longer run](../cell_v10b_catalog_handoff/README.md). The export allowlist is two TCV2 files, one CRP1 file and six CRS1 streams. Each stream concatenates one slot across all 13 chunks in original plan order. The corresponding pinned manifests give exact frame sizes.

The transfer between machines used the authenticated operator job transport to relay these public base64 files and an owner manifest. No Node, M12, TCA3, provider database, raw transaction, secret material or real user content was transferred. The owner manifest was supplied as development input. Its presence beside the data does not establish independent trust. The checker derives its expected plan from the public generation-7 fixture. The operator transferred all six streams into the destination inbox before testing staged imports. Subset sizes below describe the bytes needed for each subset. They do not imply three separate network performance measurements.

| Contents including both versions and the immutable plan | Uncompressed B | zlib B | Base64 B |
|---|---:|---:|---:|
| Slots 0, 1, 4 | 256,701 | 32,674 | 43,576 |
| Slots 0, 1, 4, 5 | 290,575 | 39,683 | 52,924 |
| All six slots | 358,323 | 51,456 | 68,624 |

An additional 2,995-byte [owner.json](owner.json) gives **71,619 application bytes** for the full base64 copy including the roster. These lengths exclude commands, file names, transport wrappers and lower-layer traffic. The raw plan alone is 148,795 bytes, both TCV2 files total 6,284 bytes and each slot stream is 33,874 bytes. Compression is strongly dependent on this structured synthetic content. It gives no estimate of compression on real model weights.

## Destination observations

Every operation in [receiver.rs](receiver.rs) opens the immutable plan with its independently supplied commitment. The three imports stage pinned shard manifests and bytes through the native public cache API. Each import exits, and the runner removes the raw slot files from that process's working directory. The subsequent receiver uses the reopened cache and the pinned metadata. A fresh materialization database is created for each complete load. It is reopened read-only before the original retained-set and TCV3 scan.

| Step | Resident slot streams | Chosen inputs | Observation |
|---|---|---|---|
| After first import | 0, 1, 4 | 0, 1, 4 | 39 cached manifests and chunks, 114,843 logical bytes. Application defers before decoding. |
| Add slot 5 | 0, 1, 4, 5 | 0, 1, 4, 5 | Two parity streams participate. 135,496 input bytes, 26 missing slots reconstructed in memory. |
| Add slots 2 and 3 | All six | 0, 1, 2, 3 | 135,496 input bytes, 26 other slots reconstructed in memory. |
| No further import | All six | All six | 203,244 input bytes, no missing slots. |

Each complete run charges 334,522 reconstruction bytes and 262,556 cache bytes for the 13 original bindings. All three complete observations agree on the 84,661-byte logical receiver, eight content chunks, seven manifests and two full TCV2 scans totaling 131,312 bytes and 14 chunks. The observed lineage agrees with the source. The no-load case is a conservative application check at three streams. There is no claim of testing decoder rejection or a damaged source.

The immutable files were stored on ordinary local disk. The initial disk-backed CAS attempt failed during the first `ingest 014` and completed zero actions. Its normalized failure appears in [observed.json](observed.json). The repeated trial used the same native budgets, same Rust receiver and same files. Only the temporary CAS workspace moved to tmpfs. After that process completed and the entire disposable cache was removed, [repeat_copy.py](repeat_copy.py) synchronized the ten immutable inputs and their containing directory, reopened the files and launched another fresh receiver sequence. All seven observations agreed. These runs establish that the ordinary files are sufficient for a later fresh local restore. There was no reboot or power-loss trial. Disk-backed mutable CAS performance and durability remain open.

## Check and reproduce

From this directory with Python 3.11 or newer and the sibling experiments in their repository layout, run the offline check.

```sh
python3 -B check_replica.py
```

The checker reconstructs the original plan commitment, validates every compressed and raw file, regenerates all 78 public shard payloads and verifies the source and destination reports. The source packet files in [objects](objects) are included. The script checks record consistency and payloads. It cannot authenticate physical location independently.

For a fresh two-machine replay, use absolute checkouts `V` and `R` at the source and destination revisions above. Use Rust 1.95.0 on both. Set `CARGO_NET_OFFLINE=true` and `CARGO_BUILD_JOBS=1`. Both builds can use existing pinned dependencies, or fresh offline dependencies as below.

On the source, from this directory, run the following.

```sh
set -eu
A="$(mktemp -d)"
(
  cd "$V"
  bash scripts/project-preflight.sh --audit
  cd trillionnium
  cargo build --offline --locked -j1 --lib -p trnm-pon-node \
    --target-dir "$A/target" --message-format=json-render-diagnostics > "$A/libs.jsonl"
)
nice -n 10 python3 -B sender.py --candidate "$V" --deps "$A/target/debug/deps" \
  --cargo "$A/libs.jsonl" --work "$A/build" --temp "$A" --out "$A/export"
```

Transfer just the nine text files and owner manifest from the resulting export directory to an ordinary destination inbox `IN` using an authorized file copy mechanism. Keep `origin.json` as a source report. The replay requires exact bytes including the supplied compression envelope. A different zlib build can produce a distinct envelope. To reproduce the receiver alone with the recorded envelope, use the checked-in files instead.

```sh
IN="$(mktemp -d)"
cp owner.json objects/*.txt "$IN/"
```

On the destination from this directory, with a disposable tmpfs workspace and the separately provided `owner.json`, run the following.

```sh
set -eu
B="$(mktemp -d)"
(
  cd "$R"
  bash scripts/project-preflight.sh
  cd trillionnium
  cargo build --offline --locked --release -j1 --lib -p trnm-pon-node \
    --target-dir "$B/target" --message-format=json-render-diagnostics > "$B/libs.jsonl"
)
nice -n 10 python3 -B replica.py --candidate "$R" --deps "$B/target/release/deps" \
  --cargo "$B/libs.jsonl" --received "$IN" --work "$B/run1" --temp /dev/shm --out "$B/first.json"
nice -n 10 python3 -B repeat_copy.py --candidate "$R" --deps "$B/target/release/deps" \
  --cargo "$B/libs.jsonl" --received "$IN" --work "$B/run2" --temp /dev/shm \
  --first "$B/first.json" --out "$B/second.json" --summary "$B/sync.json"
```

The recorded runs used the already built locked dependencies without `--cargo`. The sender's first setup stopped at an unset rehearsal flag before any export. Supplying the helper's explicit rehearsal flag enabled the fresh source run. The recorded failure occurred in the distinct ordinary-disk destination trial. To repeat that trial select a separate work and output path and an ordinary filesystem for `--temp`. A particular disk timing outcome is not guaranteed.
