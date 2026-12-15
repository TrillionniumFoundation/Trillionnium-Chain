# Complete Worker, unsigned release and native Current public CI

These are actual public CI observations on their own exact committed sources.
The full artifacts were downloaded and independently checked. Their results
do not transfer to a later commit.

| Gate | Exact head | Run / job | Outcome |
| --- | --- | --- | --- |
| Current graph Worker v10 | `7cc6ca99a3a15c457722d7d09e6ad77621267e02` | [49585018312](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/49585018312) / 152686497169 | PASS |
| Unsigned release v2 | `7cc6ca99a3a15c457722d7d09e6ad77621267e02` | Same run / 152686497724 | PASS |
| Native readback + Current v14 | `39952e27fe0e78d58ce1016eff0feb172a2d35c5` | [49586880189](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/49586880189) / 152693153591 | PASS |

## Worker

Reference execution passed all 390 unit, five flush and five stdio tests.
The fresh selected candidate passed all 458 unit, five flush and five stdio
tests. Both unfiltered phases passed formatting and strict all-target Clippy
with `-D warnings`. The 68 extra regressions are the original v9 additions.

The candidate is the actual direct child
`2358ef4c14fe31f08b8898599950d9a5d7be79f1`, tree
`10617fd82a4c18a7996ce783d39253842624c16c`. That 43-path qualification checkout
is not the published branch. Its ordinary, test-profile and unit-test binaries
each passed the unchanged donor inspector: nine selected roles, 49 objects and
116 globals. All 31 command streams and 31 source intervals were checked.
The independent raw parser accounts for the single original recovery test
whose child libtest header interleaves its result, requiring that exact sequence
before matching every listed, declared and executed name. No original test or
qualifier changed. `full_worker_accepted` is true; whole-Worker, whole-chain
and retirement claims remain false.

## Unsigned release

The original crate executed all 55 tests and its separate doctest command
(zero doctests). Twelve independent cases ran on Selfhost; five ran on Direct,
with seven outside Direct's unchanged 1 MiB input guard. Thirteen top-level
commands, 29 differential child processes and ten complete source/dependency
snapshot pairs were independently checked. Whole-crate, full Direct-domain,
service-budget, retirement and whole-chain qualification remain false.

## Native Current

The exact-head normal gate passed in 161.642 seconds: 14 native readback/Current
calls, 28 closed SQLite snapshots, 56 readback and 126 Current HIA stages,
112 physical effects and 56 real clock reads. Each call used real signing,
self-verification, reply verification and Unix transport. Seven original public
cases followed both native executions; successful bodies matched all nine
original fields, while valid unknown published no body. The original
250,000,000 ns deadline remains unchanged.

The independent audit checked all 2,305 indexed artifact members, 10,053 producer
files against genuine Git blobs and modes, 1,950 normal source records,
22 command pairs and 686 raw/state pairs. Before/after snapshots were identical.
These are fresh public CI images with their own identities in the report.

The preceding [7cc native run](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/49585018937)
failed at the original development-branch preflight before native building.
Commit 39952e27 binds the checkout to its permitted local branch while checking
the same triggering SHA, tree and clean index. No original guard changed.
The old failure remains a failure, separately retained from this successor.

## Retained bytes

`public-ci-core-receipts.tar.xz` contains 632 original result/command/raw-log
files (25,649,890 original bytes), with a per-file index. It is a compact
selection. Linked executables, full source snapshots, native state and remaining
build logs stay in the complete archives. The independent reports summarize
checks against those full archives; `files.json` binds the compact deliverables.

| Complete artifact | ZIP bytes | ZIP SHA256 |
| --- | ---: | --- |
| Worker 16903420769 | 465,320,556 | `35052ad118f9acbd61a60240ff15706618fb62e5c9f82584acda01a419fd145a` |
| Release 16900139826 | 195,841,329 | `7dd1dfe618042d7537b13fc9b6721e30fb6bc56eaf7c055180fb825984e0d422` |
| Native Current 16902918340 | 91,538,759 | `56fc674c370b4535fa9c18e9dceb602aa07bd6e12519ecc86be05d06823dadde` |
| Earlier failed native run 16902377959 | 54,508,618 | `ae663acc6ac78a47ed8347b67aaa7ff4592cc2b0ee93f384e317b8b6d2822be5` |

Complete downloaded archives remain in the execution workspace in addition to
GitHub's bounded artifact retention. Failed Worker run 49569043437 and its
focused correction remain separate historical observations. No original failure,
Rust package, production boundary or whole-chain gate is removed here.
