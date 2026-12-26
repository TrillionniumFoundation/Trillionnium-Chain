# Retained payloads, a CPV4 renewal and a signed withdrawal

Two local development issuers and 28 separate consumer processes checked the same public receiver after the [two-machine handoff](../cell_v10b_cross_term/README.md). All 14 permitted calls produced the correct parent and child outputs. The 14 other calls stopped before the first complete content scan. **Four of those stops were for a signed withdrawal while the renewed retention term was still current.**

The receiver was the actual desktop reconstruction from four selected inputs per chunk, including the 96-byte shard supplied by the second-term provider. With all prior writers closed, each trial copied its generation-8 height-99 receiver, staged shard cache, plan files and local public pins. The fixture kept the two original archives intact. Its consumer opened both databases read-only. The same child content commitment was used before and after renewal and withdrawal. No fresh payload transfer was needed.

## Independent inputs

Term 7 covers heights [20, 100) and term 8 covers [98, 110). Both contain the same parent and child, with distinct retained-set and plan commitments. The owner supplied each requested height, logical authorization time and current statement sequence. Those clocks are independent and monotone within each round. They are synthetic inputs. No platform clock was changed.

| Signed local statement | Sequence | Logical interval | Use |
|---|---:|---|---|
| Parent | 1 | [91, 115) | Parent read |
| Child | 2 | [98, 101) | First grant |
| Child | 3 | [101, 109) | Renewal |
| Child | 4 | [103, 109) | Withdrawal |

All four statements were issued in advance for each scripted round. The owner selected the original grant at its expiry, then the renewal at the same logical time, then the withdrawal beginning at 103. The fixture supplied that sequence progression explicitly. This experiment does not establish how independent nodes learn the latest view, how quickly a withdrawal propagates, or whether a branch has reached finality.

The desktop built against the public V10b M09 projection at `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`. It reused the transient development issuer from the earlier [CPV4 functional trial](../cell_dht_cpv4_authorization/README.md) with new fixture times and statement entries. Its synthetic network and parameter constants are a separate test namespace. They are independent of the Node settlement network. Each issuer created a fresh in-process development key and exited. The temporary roster occupied 2,047 bytes. The four 3,573-byte statements brought local policy files to 16,339 bytes per round. They remained local and the temporary directories were removed on normal completion. Neither the report nor the source exchange includes raw key or signature material.

## Checks in order

1. The adapter opens the selected CRP1 file with the corresponding supplied commitment. The existing [retained-set owner check](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-data-availability/src/cell/retained.rs#L295-L315) checks the exact current roster and the requested one-height horizon.
2. The original [CPV4 cached verifier](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-data-availability/src/cell/pq/content.rs#L159-L225) checks the child and then the parent with one shared two-scan session. The caller supplies distinct expected version, content and sequence pins. All checks use the normal public implementation.
3. After both grants, the receiver independently verifies the complete TCV3 lineage against the selected retained owner. It rechecks the two time-local proof handles against their current expectations. The original Cell residency and typed admission APIs load the runtime and weights. A local synthetic consumer reads all 15,358 F32 values per model and applies the earlier development fixture's `2*x + 1` transformation.
4. The offline checker regenerates every expected input and output value and checks full-vector digests, identity with the prior remote-recovery observation, both scan ledgers and every process record.

This order is an experimental application decision. The retained-window, CPV4 and lineage checks are ordinary native APIs. The composition is local and grants no production FinalUse, model activation or M16 execution rights. It neither prevents access to already copied data outside the checked path nor erases payloads on withdrawal. The observations apply to fresh processes with stable owner inputs and closed original writers.

## Functional result

| Outcome across two rounds | Calls | CPV4 complete scans per call | Typed models per call |
|---|---:|---:|---:|
| All conditions current | 14 | 2 | 2 |
| Retention term over | 4 | 0 | 0 |
| Child statement before start | 4 | 0 | 0 |
| Child statement naturally expired | 2 | 0 | 0 |
| Child statement withdrawn | 4 | 0 | 0 |

At height 99 both terms admitted the same content when the child statement was current. At height 100 and logical time 100, only term 8 passed. At unchanged height 100 and time 101, sequence 2 expired. A new process using sequence 3 succeeded without changing the cache. At heights 102 and 109 the current signed sequence 4 returned `PQ content withdrawn`. At height 110 the retention check stopped the call first.

Each successful CPV4 session reserved 14 chunks and 131,312 payload bytes. The separate TCV3 session reserved another 14 chunks and 131,312 bytes. Together that is **262,624 bytes of scan reservations per successful call** before typed residency work. These accounting values exclude repeated access during resident loading and are not measured network bytes. Rejected calls still opened the cache and read metadata. Zero complete scans does not imply zero I/O or zero CPU.

All **430,024 typed scalar outputs** matched the original distinct parent and child references. The receiver's logical cache observation remained 84,661 bytes, eight chunks and seven manifests. The successful processes averaged 46.905 ms on the desktop tmpfs fixture. This includes process startup. The small local run supplies no scheduling or WAN throughput estimate.

## Verification and native replay

Keep the adjacent public experiments together, including `cell_v10b_cross_term`, `cell_dht_cpv4_authorization` and their dependencies. From this folder with Python 3.11+ run

```sh
python3 -B verify.py
```

The compressed Base64 and zlib report holds sanitized process observations, application input hashes and build identities. The read-only checker compares observed decisions with the scripted owner views and the public numerical fixture. It cannot reverify the discarded transient statements. Native replay creates new ones.

For native replay first complete the [cross-term experiment](../cell_v10b_cross_term/README.md). Keep its quiescent short-cache trial folder, public release build and verified local dependency cache. In that recipe `$RAM/trial/short` contains the desktop state and `$W/base` holds the release build. Run with a fresh output directory.

```sh
set -eu
Q="$(mktemp -d)"
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=1
nice -n 10 python3 -B policy.py --base "$W/base" --work "$Q/program" \
  --cache "$RAM/trial/short" --temp "$RAM" --out "$Q/report.txt"
python3 -B verify.py --report "$Q/report.txt" --work "$Q/program" \
  --base "$W/base" --cache "$RAM/trial/short"
```

The actual desktop run compiled the standalone observer first using the script's `build` function and then passed `--reuse`. It checked the local binary, seven linked libraries and exact prior database and control copies after the trial. The temporary workspace was empty afterward. The original public candidate and the completed earlier experiments remain unchanged.
