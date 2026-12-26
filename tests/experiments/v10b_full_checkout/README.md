# Full tracked content at the V10b head and prospective merge

The complete [candidate](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c)
and GitHub refs/pull/1118/merge at the time of observation share one Git tree. The latter
had the original base as first parent and the candidate as second parent. The base is an
ancestor of the candidate. The retained object IDs refer to that snapshot. GitHub may
subsequently change a merge ref.

Each full checkout passed the original scripts/ci/verify_ci_source.py before and after
the original 19 registry and 43 source tests. It checked all 42,511 paths, 30,053 unique
blobs and 4,012,499,334 tracked bytes. Both lanes ran locally. Repeated methods in two
lanes count once for coverage. The identity result is independent of any native test.
It cannot retroactively turn an earlier sparse native build into a hosted workflow run.

The head index covers 281 distinct final unittest methods in 12 suites. Two first
invocations each had one error because historical Git blobs were absent in the partial
clone. Three missing objects were retrieved from the original history, including the
previous support file. Both exact suites passed on retry. A discovery pattern for a
standalone required-native-test file matched zero tests. Selecting the actual class in
test_ci_execution executed nine. The first statuses stay in test_index.json.

The V10 structure reader accepts its 18-path change and 1,687 native inventory entries
with HOLD_NO_GO. Hashes derive from the selected public tree. No independent review
authority is asserted. The separate full checkout check supplements the structural
reader without rewriting its false flags. Historical host-budget accounting retains the
original nine unsuccessful phases from commit 81f00ca6. No new phase or qualification
is attributed to that old record.

## Reproduction

Run `python3 -B verify_checkout.py` for receipt consistency. To rerun either lane use
a clean, fully materialized checkout at that exact detached commit with the referenced
history available. Pass `--source /path/to/tree --tests`. The head runs all 12 suites
and the merge runs its two source suites. Without `--tests`, source verification still
runs before and after. Head verification additionally replays the structural reader and
the original accounting reader. Git metadata, complete worktree content and the earlier
objects used for diffs are separate requirements. The verifier never switches a checkout.
