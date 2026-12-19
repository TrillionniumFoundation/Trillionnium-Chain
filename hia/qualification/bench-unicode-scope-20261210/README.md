# Bench Unicode diagnostic scope correction

This continuation inherits `8e5577b830a40fa334619549c177e389194f2342` and changes two existing Bench
test/documentation files, the sole-plan entry, and only that plan's PQ corpus
blob pin. Native product code, the complete original Rust, dependencies,
admitted inputs and all original execution budgets remain unchanged.

## Defect and correction

The hosted 99-test run at `d4b7d68b14e8bfa1ab9884aee965b617726d605a` had one
failure: the Unicode numeric test expected `OUTSIDE` for `--help=é`, although
the existing no-value flag contract and native implementation produce the
exact original Rust Clap unexpected-value error. The full hosted log and a
genuine unmodified local reproduction remain in the raw archive.

The existing test now compares original Rust and HIA exit, stdout and stderr
for `--profile=é`, `--persist-profile=é` and `--help=é`. The existing non-ASCII
`--workload` and `--strategy` refusals remain, with both attached and split
forms checked. All 50 methods and the complete attached-flag matrix remain.
The earlier README scope paragraph now agrees with its later explicit flag
contract. No method, product domain or execution budget was reduced.

## Actual final execution

* Complete `hia.tests.test_bench_main`: **50 passed in 124.752 seconds**,
  with 11,517 real ordinary-process records and no skips.
* Complete project-boundary suite: **28 passed in 13.347 seconds**.
* All 4,462 canonical inputs and 1 additional document remain
  identical before and after final execution and independent raw readback.
* Three flag pairs match all original output bytes; four attached/split enum
  forms retain the existing bounded-scope refusal.
* Nine compiled HIA parts, source inputs, diagnostics catalog, native adapter
  and compiler identity match the failed-before, preliminary-pass and final
  builds. Whole ELF bytes differ because each binds a separate private profile
  directory; whole-image equality is not claimed.

See the [execution report](report.json), [main test output](bench-main.stderr.raw),
[boundary output](project-boundary.stderr.raw),
[independent ordinary readback](ordinary-readback.json),
[changed-source identities](candidate-sources.json), and
[complete final source map](final-source-map.json.xz).

## Source preparation and retained records

The stock `git archive --format=tar HEAD trillionnium` keeps its original
30-second budget. Its actual bytes match the test capture; all 1,715 regular
members independently match their frozen modes and Git blobs. The original
subtree is `738781c06b435f19267409b39bbda6eefcc90ca3`; the lock SHA-256 remains
`6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f`.

An independent metadata directory and standard alternates supply the verified
subtree without changing shared Git configuration. Unselected historical
objects remain absent. The original checkout/archive diagnostics are retained;
whole repository object completeness is not claimed.

The member reader applies Git's actual unconfigured `tar.umask=0002`: archive
permissions are 0664 or 0775, while canonical Git modes are 100644 or 100755.
It checks every complete tar permission value, canonical executability and blob.
The first packaging reader incorrectly compared these two permission domains
directly and refused; that actual failure and its source remain archived.

The archive retains the complete hosted log, all failed archive preparations,
the 439-run unmodified failure, both separate 11,517-run complete main passes,
all original/native images and recorded streams, exact source bytes, and the
preparation commands. Prior raw logical records retain their identities; their
earlier complete compressed archive is not duplicated inside the new archive.

The [raw evidence](raw-evidence.tar.xz) has 56,595
logical members, individually read back against the
[member manifest](raw-evidence-manifest.json.xz). The
[archive receipt](archive.json) records actual hashes, counts and backward
hardlink deduplication. The [parent identity](parent.json) remains explicit.

## Limits

This is the complete existing Bench main module. It is not a new execution of
the entire 99-test Bench shard, hosted CI, all 37 groups, full Bench native
qualification, activation, Rust retirement or whole-chain completion. The old
hosted failure stays a historical failure. The 537/170/946 inventory, 26 original
packages retained, zero retirements and nine open project gates remain unchanged.
