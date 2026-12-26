# One native replay with every prefix retained

[Protocol](public_prefix_protocol.md) · [Reader](public_prefix.py) · [Process study](public_prefix_run.py) · [Counts](public_prefix_results.json) · [First order](public_prefix_time.json) · [Reverse](public_prefix_repeat.json)

The 32nd update still uses 52,296 logical bytes of published history. The cold reader passed 46,752 journal bytes to one native load, compared with 771,408 across 33 loads on the [previous reader](public_segments.md). The input length ratio is 16.5. The native library still performs its own full validation and can read the buffer more than once.

| Single host, 33 matched positions | Previous reader | One reopen |
| --- | ---: | ---: |
| Total journal lengths at load calls | 8,742,624 B | 771,408 B |
| Native loads | 561 | 33 |
| First order, read time summed | 13.920 s | 1.328 s |
| Reverse order, read time summed | 9.433 s | 0.985 s |
| Position 32, first order | 2,356.82 ms | 76.01 ms |
| Position 32, reverse | 617.24 ms | 28.56 ms |

The new reader was faster at 30 of 33 positions in each run. Wall time includes process startup and filesystem orchestration. Large changes between orders limit timing extrapolation. The size ratios follow exactly from the format. The earlier study used a different machine load. This table uses only paired remeasurements on identical histories.

## Why the historical checks survive

Use the same registered scope, cooperating exclusive lock and private staging area as the earlier reader. Check every segment's complete framing. At zero the expected root is zero. At position i greater than zero, take the last 32 bytes of record i as a *candidate* root. Require each stored head and export to equal its canonical encoding for that count and candidate root. Require the one declared scope on every record. Finally pass the complete journal, final stored head and final stored export to the unchanged native authority. No stored export is replaced with a computed substitute.

The native [pinned reopen](../../trillionnium/crates/trnm-checkpoint-store/src/lib.rs) checks the complete journal with a fixed expected length, including ordered record links and state transitions. Successful replay establishes each candidate root in sequence. The stored historical pairs therefore agree with the roots reached by that same replay. A structural check on its own is insufficient. An interior record edit can leave the last 32 bytes untouched. The native replay rejected such changes in both runs. This argument is restricted to the current pinned format and single-scope histories. The adapter rejects even a repairable earlier local head if it differs from the exact canonical bytes. It makes no claim of equivalence on inputs requiring repair.

With n successful advances, a cold reader supplies 1461n journal bytes, against 1461n(n+1)/2 before. A new writer checks the previous state and the proposed state at each step. Its counted load bytes sum to 1461 times the sum of the first n positive odd numbers, or 1461n². After 32 advances this is 1,496,064 bytes over 65 loads, with 98 total native calls including registration and compares. This excludes native internal I/O and application data. No independent custody is added. Complete rollback, power loss, real work acceptance and payment remain outside this experiment.

## Checks

All eight equal-length content changes were rejected by both readers. Each full run also reproduced the earlier 28 exits, four two-process races and five structural refusals exactly. Thirty unit tests passed. Use a fresh temporary directory with the [same compiled probe](public_step.md).

~~~sh
set -eu
out=$(mktemp -d)
python -B -m unittest test_public_prefix_results test_public_prefix test_public_segments test_public_generation test_public_step test_capacity_v3_owner test_capacity_v3_finite
for order in a b; do
  python -B public_prefix_run.py "$PROBE" "$out/time-$order.json" "$order" >"$out/result-$order.json"
  cmp public_prefix_results.json "$out/result-$order.json"
done
~~~
