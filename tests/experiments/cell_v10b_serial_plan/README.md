# Planning nine local owner operations with one stopped copy

We tested a single ordered preview against nine fresh per-operation previews on the same public V10b fixture. The native input is `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`. The new local controller builds on the [individual checkpoint experiment](../cell_v10b_intent_pin). The original failed copy and all candidate libraries remain unchanged.

## What executes

The starting point is a complete stopped height-109 producer from the [active recovery experiment](../cell_v10b_active_accounting). A new receiver reobserves the same 48 outstanding payments and admits the same empty height-110 block. Both terms have expired by then. No new payment or version use occurs during retirement.

1. One closed copy of this height-110 receiver runs the original two root retirements and seven member retirements serially, in one process. It records the exact owner observation, contract, funding claim, native return and both inventories for every transition.
2. A separate local approval process checks its initial exact catalog pin, the chain and M12 context, all nine identities, their order and the continuous sequence of expected states. It persists the complete trusted plan before the first live intent. This local authorization assumes a trusted operator and exclusive access to the fixture.
3. The sole live step command accepts **no operation number**. It examines the authorized plan and all existing intent, match and completion records. It requires a contiguous completed prefix, at most one unfinished item and exact agreement of every existing marker with its authorized item.
4. On a new item the controller writes and syncs just that intent. The next process executes the named operation only at the exact pre-state. A process finding the predeclared completed state instead reconciles the exact result. Then the confirmation process reopens the exact pin and writes the completion record. Only the next consecutive item can follow. A final extra step confirms the completed plan without another retirement.

Every item used four separate live processes. The two root operations tested stale application pins after the normal owner exits, followed by the precommitted transitions 4 to 5 and 5 to 6. The seven physical members do not advance the catalog generation. The controller still checks each named member's exact native replay and verifies unchanged inventory. The shared member remains protected until both roots have retired.

The measurement harness separately copies the stopped native state immediately before each operation. On this isolated copy a one-step control previews the corresponding item. These control outputs never determine the live plan. The complete plan was already durable before any of them ran. A mismatch stops the experiment. The controls share the same old state, operations, expected receipts and native reads with the measured sequence. This design gives matched preparation costs while executing the live sequence once.

## Validation

All nine native control responses agreed with the consecutive plan and with the previous independently checked receipts. The 36 stage responses and terminal repeat agreed too. The final joint observation matched the complete earlier development result at height 110 and M12 sequence 837. The journal root remained `3db34ce92528415c7c5cc8daf6f48fb450d70682b5460e879100291aeee70ea5`. All 54 observed historical payments totaling 47,994 units, each account balance, the two catalog inventories and the original service plan identities agreed.

This experiment measures planned voluntary exits after each complete stage. It assumes a trusted local controller, single writer, stable owner context and deterministic operations with no external side effects. The preview rule cannot reconstruct missing authorization for a historical copy. Mismatched current states, concurrent writers, missing markers, interrupted filesystem syncs, disk power loss and authorization across operators are outside these observations.

## Cost accounting

The consecutive plan reduced copied logical data by **106,868,472 bytes (88.89%)**. Preparing and approving it took 6.067 s against 20.257 s for the nine separate controls, saving 14.190 s (70.05%) in this run. The complete 13,439-byte approval was additional to the 40,287 bytes of individual intent, match and completion records. The two 44-byte root pin replacements remained necessary.

| Preview strategy | Copies | Logical copy bytes | Allocated copy bytes | Wall s | CPU s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Per-operation control | 9 | 120,222,935 | 123,674,624 | 20.257 | 20.252 |
| Consecutive preview | 1 | 13,354,463 | 13,737,984 | 3.998 | 3.996 |
| Separate approval step | 0 | 0 | 0 | 2.069 | 2.064 |
| Consecutive plus approval | 1 | 13,354,463 | 13,737,984 | 6.067 | 6.060 |

The runs used tmpfs on the same Linux host, with one worker and nice +10. The copy helper took 92,091 µs for nine copies and 12,052 µs for one. The 80,039 µs difference accounts for less than 1% of the reduction in preparation time. Most of the saving came with fewer separate native process starts and repeated owner reads. The experiment did not isolate each internal library cost.

| Measured activity | Read bytes | Written bytes | Read calls | Write calls |
| --- | ---: | ---: | ---: | ---: |
| Nine controls, including copies | 1,106,968,573 | 120,393,125 | 238,788 | 2,244 |
| One preview, copy and approval | 236,193,689 | 13,493,463 | 54,133 | 344 |
| Shared 36 live steps | 3,874,393,989 | 218,537 | 945,881 | 2,323 |

These are deltas of each measured process's own Linux `rchar`, `wchar`, `syscr` and `syscw` counters. They include repeated reads, process streams and measurement overhead. They do not estimate physical device traffic, unique data or network wire bytes. Copy counters include file inventories and control checks. Source-level payload counts and allocated sizes therefore should not be added to these totals. Each child counter stops before its diagnostic line. Raw metadata also records individual stdin, stdout and diagnostic sizes.

The common 36 live actions took 77.897 s wall and 77.870 s CPU. Adding the same measured live actions, initial joint recovery, empty-block admission, terminal replay and final verification to each strategy yields **142.064 s versus 127.874 s**, an accounting difference of 9.99%. These are calculated subtotals sharing one execution, not independent end-to-end benchmarks. They exclude compilation, the previously stopped producer, common source initialization, unmeasured harness overhead and offline verification. Control previews were interleaved with live steps while the consecutive preview ran first. Cold filesystem caches and timing order were not randomized.

The 36 fresh live processes now dominate measured logical reads. A future optimization should test whether a single process can safely reuse an existing native owner session across actions, while retaining the same durable boundaries and exact restart behavior. This run supplies no measurements for that alternative.

## Checking and running

From this directory with the public sibling experiments available, use Python 3.11 or later.

```sh
python3 -B check_serial.py
```

The verifier reconstructs every owner identity, marker, state and prior receipt using the earlier independent checkers. The fresh plan and seal are Base64 over zlib. The other equal native responses are represented by their exact earlier bodies and fresh full JSON digests, timings and process counters. The optional work check also reads all 51 raw responses and all durable marker files.

To generate a new sample on Linux, first follow the [individual checkpoint reproduction](../cell_v10b_intent_pin/README.md) in a fresh work root. Keep the paired history and environment variables from that run, including `W`, `V`, `DEPS`, `CELL_ACTIVE` and `CELL_OPEN`. Use its original stopped producer. Then execute the following from this directory. If the previous build used an explicit Cargo artifact file, pass the same optional argument to both Python commands.

```sh
set -eu
export CELL_PIN="$W/individual"
mkdir "$CELL_PIN"
cp ../cell_v10b_intent_pin/*.py ../cell_v10b_intent_pin/*.rs "$CELL_PIN/"
cp -R "$W/out" "$CELL_PIN/records"
(cd "$V" && bash scripts/project-preflight.sh --audit)
nice -n 10 python3 -B serial.py --candidate "$V" --deps "$DEPS" \
  --source "$W/earlier/history" --work "$W/serial" --out "$W/serial-out"
python3 -B check_serial.py --candidate "$V" --deps "$DEPS" \
  --work "$W/serial" --records "$W/serial-out"
```

The measured run reused the prior stopped producer and existing Rust 1.95.0 dependencies. Independent producers can differ at the SQLite file level, so a fresh run uses its own paired receipt set. The new implementation is an application experiment with unchanged native budgets and no production endpoint.
