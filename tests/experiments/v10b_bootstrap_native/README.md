# Joining from a retained V10b packet archive

**Three fresh AuthenticatedV1 receivers cleared 127 blocks in under six seconds at the 64-transfer load. All three exceeded that interval at 256 transfers.** With the local archive already present, all six finished within eight seconds and checked the next release. These are observed elapsed times for a specific development workload. The six and eight second cuts are declared model scenarios. The Node has no new qualification setting.

## Measured backlog and service comparison

Each entry below is measured from immediately before opening the joining store to the end of all checks at height 127. The local comparison applies the [previous finite profile](../v10b_bootstrap_service/) with identical local archive availability, zero link serialization and zero propagation. The earlier 8 Mbit/s example used a different service path and cannot be used directly as the local control.

| Transfers per populated block | Measured backlog seconds in run order | Local profile seconds | Per-height costs above profile | Qualify by 6 s | Qualify by 8 s |
| ---: | --- | ---: | ---: | ---: | ---: |
| 64 | 4.834, 5.444, 4.986 | 6.090 | 42 / 381 | 3 / 3 | 3 / 3 |
| 256 | 6.527, 6.482, 6.421 | 7.629 | 2 / 381 | 0 / 3 | 3 / 3 |

The previous profile overestimated the total in every trial and was too pessimistic about six-second entry for load 64. Yet individual measured blocks exceeded the corresponding profile by as much as 3.286 ms at 64 and 1.400 ms at 256. A pointwise maximum from steady operation is inadequate as a guaranteed service envelope. The profile deliberately charged residual work from both owners to a single service stage. This trial has one fresh joining receiver and precomputed reference answers. A lower total does not show that any Node operation became faster.

The final successor used 73.7–98.2 ms from its recorded release until all application checks completed. Close, reopen, full state and packet recovery and the final query replay added another 237–488 ms. The [per-run account](summary.json) separates the receiver activation cut from full evidence completion, the deliberate wait for the next release, each deadline and terminal recovery. The measured ten-second gate is explicit in every run. Waiting time is excluded from the backlog and the successor service duration. It remains in the full process duration.

## What ran

[The external caller](native_observer.py) starts with the unchanged [original development replay](../v10b_history_scaling/). The original Legacy producer and AuthenticatedV1 receiver create and verify the exact pinned histories. Extra source work retains each complete state and obtains full Legacy confirmation bytes at the joining reader's development clock. The source stores complete recovery and close before the new receiver opens. The same six library digests, Cargo stream and compiler profiles match the original V10b records. The generated observer is separate from the Node.

The [joining loop](catchup.rs.in) creates a fresh AuthenticatedV1 directory from genesis. It uses the encoded in-memory archive for the first 127 packets and releases the final packet at a separate application gate. Each packet goes through independent decoding, round-trip encoding, target and block checks, original admission, activation, state comparison, ledger accounting and all due confirmations. The receiver compares actual response bytes to the source answers at the same observed time, then applies the original identity, ancestry, depth, work, eligibility and authority assertions. No precomputed state, answer or root is installed in the new owner. The caller also closes the joining store, reopens it and verifies every recovered packet, the final state and all final answers.

One short smoke process covers 15 queued packets and one successor. Six full processes cover 127 queued packets and one successor, alternating the two transfer loads in pairs. Each full history contains 80 populated blocks and exactly 5,120 or 20,480 distinct confirmed transfers. Online calls observe 80 batches at depth five and 80 at depth six. Another 80 batches check recovery. The last batch at height 128 has the same answer again on reopen. Repeated observations generate no additional confirmed transfers. Neither the smoke run nor the source preparation phase contributes a measurement to the table.

### Three different clocks

1. The installed development clock used by the joining receiver is the fixture timestamp at height 127 throughout the backlog and then at height 128. It never rewinds to an old block timestamp. The prepared source obtains additional real API answers at those times, so the comparison does not rewrite previously stored responses. The original source replay retains its original per-height clock.
2. A monotonic clock records opening, each packet, the release gate and recovery. The last packet is withheld until one fixture spacing after opening begins. If the backlog clears earlier, the caller sleeps only for the remaining interval. In the full runs the actual wake and release were 55,738–78,584 ns after the nominal ten-second point.
3. The finite participation model places these elapsed times on a declared nanosecond axis. Earlier packet availability, producer binding, work weights and initial score are explicit scenario inputs. At request time all first 127 packets are present. A score offset of one and increments of two apply as in the earlier service model. Opening completes before the syncing event. A measured view is exposed only after all checks at that height. The joining process itself has no protocol authority to certify this model.

## Qualification cuts and inherited deadlines

The [time reconstruction](timing.py) charges the interval between successive completion marks to each queued block. For the successor it charges only the interval from the measured release. In the zero-link recurrence, these terms plus opening and the release gate must reproduce every recorded completion exactly. For entry at q, every block i must finish by the later of q and its original deadline. This is the [finite criterion](../v10b_bootstrap_service/) for a monotone single path. Two policies apply that criterion to each recorded trajectory.

* **Earliest** is the retrospectively earliest sustainable cut given all later completions. It would require future service guarantees to use prospectively.
* **Complete** waits for all original 127 blocks and their checks. It still owes the successor by its original deadline. Where the original 127 deadline passed before the backlog completed, the observer is counted only at the 128 deadline. It receives no credit for being qualified at the missed cut.

The initial post-processing check expected an exactly ten-second release. It disagreed with the measured wake time. The [tests](test_native.py) reproduce that difference. Both interpretations are now checked separately. The nominal comparison charges wake slippage to service and keeps the earlier ten-second deadline origin. The recorded comparison uses the measured release plus the **same** delay. Every application completion time stays fixed. The first 127 deadlines are identical. Neither treatment grants a fresh delay to the entrant.

The [original V10b cohort checker](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/formal/pon-nakamoto-v1/dynamic_participation_v1.py#L462) accepted all 48 combinations of six runs, two delay scenarios, two entry policies and two release conventions **with their actual membership cuts**. There are 42 distinct input digests because some entry policies coincide. The [receipt](cohort.json) records the first inherited floor in each case. The same deadline classifications hold under both release conventions. All formal evaluations leave qualification at **HOLD_NO_GO**.

No provider discovery, network download, untrusted archive service, node departures, concurrent writer, reorganization, later branch, production clock calibration or long-run resource guarantee was tested. The one successor checks only a finite handover. The preparatory phase and stored expected responses would not be available as an independent source of truth in live operation.

## Reproduction

Use Python 3.11+ from the public repository root. The [reader](verify_native.py) restores exact process output bytes from compressed text records and shared histories, checks timings, original verdicts and the new owner's 52 non-time observations per admission and activation. Use a clean read-only V10b checkout for the original formal checker.

```sh
bash scripts/project-preflight.sh
d="$PWD/tests/experiments/v10b_bootstrap_native"
python3 -B "$d/verify_native.py" "$d/observations"
python3 -B "$d/timing.py" | cmp - "$d/summary.json"
python3 -B "$d/timing.py" --source "$V10B" | cmp - "$d/cohort.json"
python3 -B "$d/test_native.py" --source "$V10B"
```

For a new Linux run use Rust 1.95.0 and a matching locked offline Cargo test-profile library JSON stream as described in [the prior observer](../v10b_confirmation_overlap/). The runner links only the external caller. No native checkout or artifact is modified.

```sh
set -eu
export RUSTUP_TOOLCHAIN=1.95.0
work=$(mktemp -d)
python3 -B "$d/run_native.py" --root "$V10B" --cargo-json "$STREAM" --out "$work/smoke" --smoke
python3 -B "$d/verify_native.py" "$work/smoke" --smoke
python3 -B "$d/run_native.py" --root "$V10B" --cargo-json "$STREAM" --out "$work/full"
python3 -B "$d/verify_native.py" "$work" --pack "$work/data"
python3 -B "$d/timing.py" "$work/data"
python3 -B "$d/timing.py" "$work/data" --source "$V10B"
```
