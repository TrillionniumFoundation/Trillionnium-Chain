# Reusing the native owner during restartable settlement

This local experiment compares the same 36 durable stages with four process schedules. It reuses two handles inside a session, the native Node and the M12 journal. The application still checks the full approved plan, durable markers, catalog, exact pin, inventory, native operation, chain snapshot and journal at every stage.

The V10b input is `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`. No library was changed. The observer reuses the ordinary methods and the [previously verified transition logic](../cell_v10b_serial_plan) with a different lifetime for two objects. The protocol, schedules, fixed conditions and acceptance requirements were recorded **before** the native run in `protocol.json`, SHA-256 `8faa79bcaf77566ebcc6398f046c3d144d954c3e43a494861221c5a3a47fcd12`.

## Test design

The producer rebuilt the first 109 development blocks from public synthetic fixtures. It reproduced all seven producer outputs including the service history, the 54 old-term acceptances and six payment observations before the producer exited. It had no prior stopped database as an input. The receiver used the newly generated file group, preserved WAL companions and 174 original target acknowledgments. It recorded the missing 48 observations, advanced through the same empty height-110 block and obtained the nine-operation preview on a separate copy.

All four schedules started from identical copies of the same closed height-110 source. Every schedule separately approved the complete plan and used the same root-first retirement order. The new session parameter limits only how many stages the caller may process before exit. The active cursor derives the next item and stage from durable state. The caller cannot choose an operation index.

Each of the two root and seven member retirements has four stages.

1. Write and sync the intent, reopen the owner and observe the exact prior state.
2. Perform the operation with its authorized native receipt and keep the old application pin.
3. Match the previously authorized target. Advance the exact root pin or check the named member's idempotent native readback. Sync the match record.
4. Reopen the exact pin, require the match and sync the completion record.

Each stage rereads the plan and available marker files. It compares all existing marker contents with the authorized operation, verifies the exact stored pin, and compares the chain snapshot and full M12 report against the start of that session. The controller still uses a fresh catalog open and plan read inside the original step logic. A session reuses no cached authorization decision. An independent process follows every schedule with one extra terminal confirmation and another process performs the full native joint readback.

## What the boundaries establish

All four schedules produced exactly the same 36 native responses and marker summaries. The checker recomputes the expected prefix length, marker bytes, pin, M12 sequence and journal root at each position. It reconstructs every process's complete stdout digest from prior public response bodies and the boundary summaries. The optional work-directory check reads the raw outputs and the 27 terminal marker files per schedule.

| Schedule | Stages per session | Intermediate exits | Coverage |
| --- | --- | ---: | --- |
| cold | 36 sessions of one | 35 | Every boundary before the final confirmation |
| single | 36 | 0 | A single session followed by separate terminal checks |
| offset | 1,5,5,5,5,5,5,5 | 7 | Exits after stages 1, 6, 11, 16, 21, 26, 31 |
| item | 9 sessions of four | 8 | Every boundary between complete operations |

The offset schedule directly reopens after each kind of intermediate stage, including a completed owner change before pin promotion. Offset and item together exercise 14 distinct intermediate cuts. The one-stage control reopens at all 35 nonterminal cuts. The single-session run checks its markers and owner state at all 36 boundaries without exiting between them. These are clean process exits at stage boundaries. They give no power-loss guarantee for a write in progress.

All final readbacks end at height 110, M12 sequence 837, with the same seven measured account balances, 54 historical payments totaling 47,994 units, zero occupied catalog bytes and journal root `3db34ce92528415c7c5cc8daf6f48fb450d70682b5460e879100291aeee70ea5`. The workflow grants no new payment, service, activation or model-use authority. It assumes one trusted writer, a stable approved plan and no concurrent change of owner context.

## Timing and I/O

The measured 36 stages took **81.844 seconds** in separate processes and **11.793 seconds** with one native session. The difference was 70.051 s (85.59%). Total logical read bytes fell by 95.26%. All four schedules emitted exactly 25,834 stdout bytes for the 36 stages. Logical writes differed by only 840 bytes between the two extreme schedules.

| Schedule | Live sessions | Stage wall s | Stage CPU s | Read bytes | Written bytes | Wall s including schedule checks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| cold | 36 | 81.844 | 81.775 | 3,910,125,820 | 224,793 | 105.762 |
| single | 1 | 11.793 | 11.790 | 185,366,390 | 223,953 | 35.735 |
| offset | 8 | 25.432 | 25.428 | 930,318,276 | 224,121 | 49.311 |
| item | 9 | 27.885 | 27.867 | 1,036,739,974 | 224,145 | 51.458 |

The one-time public producer took 93.597 s and the shared recovery, block advance and preview took 26.052 s. Including each schedule's own checks reduces the comparison between the two extreme schedules to a 66.21% wall-time saving. It leaves about 24 s for approval, a further cold confirmation and full independent verification in both cases.

A linear fit to the two endpoints gives 9.791 s of work plus 2.001 s per session for this fixed plan. It predicts 25.803 s for offset and 27.804 s for item. Observed differences from these predictions are −1.44% and +0.29% respectively. These are descriptive residuals for two other schedules in the same run. A change in scale, workload, history length or host would require new measurements.

“Stage” covers process startup, native checks, transitions, durable markers and output. “Including schedule checks” also counts that schedule's own approval, separate terminal replay and full native verification. The four schedules each started from an independent copy. These are measured subprocess sums. They exclude compilation, copying, the Python harness, and the common producer, recovery and preview.

The Linux counters are each process's own `rchar`, `wchar`, `syscr` and `syscw` deltas around normal application execution. They include repeated file reads, process streams and measurement overhead. The counters stop before the diagnostic line. The producer's explicit exit has measured time and output but no final process counters. No physical disk speed, network throughput or cold page-cache behavior is inferred. All runs used one host and tmpfs, with one worker and nice +10.

The measurements favor retaining the native owner handles while the authorized context is stable. Keeping one session per complete operation still bounds how long each process holds the handles. A caller can choose that shorter lifetime and retain much of the observed saving. The schedule comparison is a single fixed-order trial. It does not isolate process startup from the Node and M12 open costs or give a latency distribution.

## Public-only verification and replay

The measured native run used a new isolated directory containing only public experiment files. It included 114 files totaling 1,133,160 bytes from 15 sibling experiment directories, listed in `public_inputs.json`. The harness removed `CELL_*` overrides and `PYTHONPATH`. It used the candidate checkout and the already built ordinary libraries as explicit external build inputs. It did not copy or read an earlier producer's physical database. A second clean copy was checked using the published files and recorded results.

With the public experiment tree available, Python 3.11 or later can verify the recorded run without Rust, prior private files or a network connection.

```sh
python3 -B check_session.py
```

To reconstruct only the measured public file set and verify it in isolation, run this from the experiment directory. Use an executable temporary filesystem for a later native run.

```sh
set -eu
W="$(mktemp -d)"
python3 -B public_copy.py "$W/public"
cd "$W/public/cell_v10b_owner_session"
```

The copy helper uses the pinned sibling manifest and a fresh destination. It will report if a file differs from the measured revision. To replay all development processes from this isolated copy on Linux, set `V` to the pinned public candidate checkout and `DEPS` to its ordinary Rust 1.95.0 test-profile dependency directory. Use the locked offline dependency preparation in the [catalog fixture](../cell_v10b_catalog_handoff/README.md) when starting without existing libraries. If using a freshly built artifact list, pass the same optional `--cargo "$W/libs.jsonl"` to both commands.

```sh
export TMPDIR="$W" RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true
(cd "$V" && bash scripts/project-preflight.sh --audit)
nice -n 10 python3 -B session.py --candidate "$V" --deps "$DEPS" \
  --work "$W/test" --out "$W/results"
python3 -B check_session.py --candidate "$V" --deps "$DEPS" \
  --work "$W/test" --records "$W/results"
```

A fresh work directory is required. The command creates synthetic development stores, local receipt files and observer binaries. No local deployment credentials or remote hosts are inputs.
