# Recovering two synthetic releases with a warm or empty cache

This isolated experiment connects the pooled design in the
[availability analysis](../cell_storage_window_v1/README.md) to the
[retained Cell implementations](../../../trillionnium/crates/trnm-data-availability/src/cell.rs).
The production Rust tree and signed formats stay unchanged. The
[development plan](../../../docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)
remains authoritative.

## Observed scope

The [fixture](outer_local_v1.rs) ran on one Linux machine, using six
directories, two short-lived producer databases and fresh consumer
databases. Each version has 65 deterministic 16 KiB data blocks and 14
outer parity blocks. The second version changes the eighth block and
uses the first release ID as its parent. Both producers are dropped and
their directories removed before retrieval. Source bytes are regenerated
only for comparison. The six shard slots share the same physical host.
No WAN, GPU, model quality, independent custody, public admission,
consensus permission or deployment result is implied.

The [observation](observed.json) came from the displayed Rust fixture
in a separate checkout of `96709a46cce0299f14d965face4093ff53b57092`.
The exact Rust source tree is pinned in the [runner](run.sh). A
nonroot Linux checkout with Rust 1.95.0 can repeat the run from the
repository root with `bash scripts/experiments/cell_outer_recovery_v1/run.sh`.
It builds a fresh isolated integration test, checks release-mode Clippy
and prints a temporary output path. From this directory run
`python3 -B verify.py` to check the archive and recompute the table or
`python3 -OB test_verify.py` for the [accounting tests](test_verify.py).
Elapsed times are single observations. No timing target is inferred.

## Roles of data, membership and ordering

Each TCM1 names one block. Each native CRS1 codeword has six positions.
Any four valid positions suffice. TCR1 names the 65 data members as a
set. Swapping two input IDs leaves its ID unchanged in the test. An
independently supplied ordered catalog fixes the row-to-manifest mapping
and the parity members. This is a test input, with no new wire format,
distribution service or trust policy. Production loading would require
the owner's validated layout, dependency and execution roots.

An intact cache is reused only through target-verified content bytes.
A previous row envelope does not serve as a target manifest. The test
checks a same-content row with a different version ID, duplicate ordinals,
changed data and an insufficient survivor count. It loads both versions
from read-only reopened native stores, verifies the release and compares
every materialized data member. The two versions share zero manifest IDs.
The warm store holds 130 manifests and 66 distinct data chunks.

## Exact recovery condition

The experiment interprets each byte column as 65 evaluations of a
polynomial of degree at most 64 on distinct points 0 through 64 of
GF(256) under the same field representation as CRS1. Parity extends it
to points 65 through 78. Two such polynomials agreeing on 65 distinct
points have a difference with at least 65 roots, forcing equality.
Given fewer points one can add a nonzero multiple of the product of
their linear factors without changing the samples. Thus 65 is necessary
for unique reconstruction by this code with no other information. The
fixture refuses incomplete rows and accepts only independently pinned
data. It cross-checks the interpolation on all 15 four-of-six position
sets against one native codeword. The outer code is test-only.

After two directories go offline, four positions per row remain. One
more position goes offline in each of 14 data rows. The 51 intact data
rows and all 14 parity rows recover both complete releases separately.
With a fifteenth such erasure, 64 rows survive and cold recovery refuses.
For the warm update, 64 unchanged data rows are available locally. The
fixture also removes a position in the changed data row. A single target
parity row then suffices with those 64 cache hits. The checkout has no
producer in any of these reads.

## Encoded byte accounting

One CRS1 piece occupies 4,096 + 81 bytes. Each version stores 474 pieces
for 1,979,898 bytes. After the 14 erasures a cold scan reads 65 × 4 + 14 × 3
pieces for 1,261,454 bytes. This includes partial reads of unavailable
rows. A warm migration checks 65 native TCX1 recipes for old and new
manifests, with exactly 64 cache hits. The [reader](verify.py) computes
the following content budgets. The receiver already knows the trusted
ordering and expected identifiers. Missing-file lookups, catalog
distribution, local database I/O, routing and transport overhead are
outside the sums.

| Receiver case | CRS1 bytes read | Descriptor or recipe bytes | TCR1 bytes | Total |
| --- | ---: | ---: | ---: | ---: |
| Cold, all data rows readable | 1,086,020 | 17,355 | 2,267 | 1,105,642 |
| Warm, changed row readable, TCX1 | 16,708 | 20,475 | 2,267 | 39,450 |
| Warm, changed row readable, direct TCM1 budget | 16,708 | 17,355 | 2,267 | 36,330 |
| Warm, three partial pieces then parity | 29,239 | 20,475 + 267 | 2,267 | 52,248 |

TCX1 includes its target TCM1. Adding both would double count. The
direct TCM1 budget is an alternative accounting using the same
descriptors, with the recipe derived locally. Neither metadata budget
measures an exchange over a live network. The warm TCX1 case saves
96.43% of these bytes against a full readable cold download. This
depends on only one data row changing. Retaining both complete coded
releases still costs twice one version on the six stores. A receiver's
cache savings give no automatic reduction in that storage requirement.
