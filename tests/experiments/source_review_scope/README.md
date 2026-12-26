# How much source identity do the V10 review receipts provide?

**488 of the 642 rows** in the public [V10 ledger](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V10.json)
have a reference to a test log digest that names a Git commit with the
same ordinary file at the same path. Only 68 of these rows name the row's
own origin commit in such a reference. A matching blob is an identity
check on one file. It gives no evidence by itself that the file ran, the
dependencies were identical, the tests passed, or the complete revision
meets a release requirement.

[The candidate](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c)
is separate from the base of this experiment branch. The calculation
uses immutable public Git objects. It does not change the official
checker, the ledger, the candidate, or any production qualification.

## Three different denominators

* The 642 paths reference 995 distinct receipt records 2,420 times.
  There are 643 static reviews, 25 test observations without a raw log
  and 327 test-log digest records referencing 322 distinct log digests.
* There are 1,687 links to records of the test-log digest kind. Of these,
  138 have no named test commit. The remaining 1,549 are checked against
  111 Git trees. The results are 107 same-origin matches, 1,258 identical
  blobs at another revision, 113 different blobs and 71 absent ordinary
  paths. Multiple links can concern the same path or execution.
* The table uses exactly one category per path, taking the first
  applicable category from top to bottom. It summarizes the best available
  source identity, without scoring a test outcome.

| Strongest log source link, then other evidence | All paths | Latest source delta |
|---|---:|---:|
| Same path and blob at the row's origin | 68 | 0 |
| Same path and blob at another named commit | 420 | 0 |
| Named commit has different content at the path | 12 | 0 |
| Named commit lacks the ordinary path | 3 | 0 |
| Digest present without named test commit | 56 | 13 |
| Test observation without raw log | 42 | 0 |
| Static review only | 41 | 5 |
| **Total** | **642** | **18** |

An earlier version can be a relevant comparison. A missing match does
not establish a failed test. Neither cross-revision identity nor the
presence of a receipt supplies an independent test run. Obtain the
original log, target names, configuration, source revision, environment,
dependency inventory, raw result and scope before counting a fresh pass.

## Current change and independent run

From V9 at 800125f7 to checkpoint 75952bcb there are 18 changed paths,
including the two V10 scripts. Two metadata paths change in the direct
child 7f00287d. The 18 rows cite 31 distinct records, including ten
different log digests. None of those ten records names a test commit.
The five static-only rows are the two V10 scripts, the embedded native
inventory and two SQLite boundary source files.

We separately ran the original structural checker on a clean sparse
checkout at 7f00287d, including all eight predecessor ancestry checks and
the current source diff inputs. It reported 1,687 native inventory paths,
166 advancements, 476 additions and PASS_STRUCTURAL_CURRENT_SOURCE_HOLD_NO_GO.
All 21 tests of the original V10 structural module passed. This new check
does not edit or backfill any of the earlier ledger receipts. The original
private validator, full physical worktree, historical semantics, signer
authentication, cryptographic acceptance, production activation and
whole-chain PQ qualification remain outside this result.

## Reproduce

The three local tests cover classification, duplicate references,
non-equivalent source links, and arithmetic on the pinned [results](results.json).

```sh
d=tests/experiments/source_review_scope
python3 -B "$d/test_scope.py"
```

For an independent recount, use a local public Chain Git repository with
the exact V10, checkpoint, V9, both new metadata blobs and all 111 named
commit trees in the result's log_source_trees map. This can require refs
outside the shallow tip history. A missing tree aborts the run. The
[reader](scope.py) requests no historical log blobs, ignores replacement
objects and disables lazy fetching. It validates canonical receipt hashes,
bindings, parentage and current row identities, then reads only Git tree
metadata for the named test sources. Supply the repository path as C.

```sh
set -eo pipefail
python3 -B "$d/scope.py" "$C" | cmp - "$d/results.json"
```

For the upstream structural check use a clean checkout of the exact
candidate, with predecessor history and the required source and review
objects already present. The following commands are independent of the
row-level recount.

```sh
cd "$C"
bash scripts/project-preflight.sh --audit
python3 -B scripts/ci/check_pq_current_source_successor_v10.py \
  --root "$PWD" --structure-only \
  --expected-head 7f00287d4b0a1a6af9bc55d33b002afc1de5556c \
  --expected-tree 61d589a3f3803d3a5d2cf4dde7c6987d912e8c51 \
  --expected-manifest-sha256 d79b7ce224c46a9e9a2b0c8618dc4afba99fbfcca56dade24c957518f1748329 \
  --expected-review-sha256 6d5d9c1be315b2c1cf901dd2a2a87649553c1d1306f628d4ce0fd6775578a2b9 \
  --expected-current-delta-sha256 27241d7473147b9e4ec1f7a290d702d5c973221961b9fae2762b15b4807285ca
python3 -B scripts/ci/test_pq_current_source_successor_v10.py
```
