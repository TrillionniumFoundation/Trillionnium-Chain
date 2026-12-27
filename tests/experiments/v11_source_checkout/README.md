# Complete checkout identity at the V11 change

The [candidate](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/66585be5b018df47fcc005ea9cb9ef544dd3e88d)
and the observed prospective merge have the same tree,
`d21ed868cdca076817ba0cdb8f004fd1bcda58ed`. The temporary merge
`e13f56a2154c67a7cee91fc382d1ccd73de873f8` had main as first parent
and this candidate as second parent. This names an observed GitHub ref
that can move later. No merge was performed here.

The original full physical source verifier ran before and after the
three test suites below at each detached checkout. All four checks
report **42,515 tracked files, 4,014,639,119 bytes**. A separate tree
listing has 30,058 distinct blobs. No source status was inferred from
Cargo or cached test outputs.

| First-party unittest module | Head | Prospective merge |
|---|---:|---:|
| test_pq_current_source_successor_v11 | 16 | 16 |
| test_project_boundary | 55 | 55 |
| test_ci_source_integrity | 43 | 43 |
| Distinct methods in each lane | 114 | 114 |

The same 114 method names passed in both lanes. The first two suites
also passed on a preliminary sparse head checkout. The full head and
merge were assessed sequentially on one machine in one worktree. This
is a local reproduction of specific source checks only. The physical
source verifier and the V11 structure reader have different scopes.
The latter retains its original false flags, including full physical
worktree verification and original private validator execution.

## What changed

Relative to [V10b](../v10b_full_checkout/README.md), two commits add four
paths and modify six. The previous README already existed as an empty
blob. Its 3,321 bytes now point to the sole development plan, inventory,
ownership, consensus and Cell handoff documents. It is an entry point.
The sole development plan and current implementation inventory have no
diff in this interval. See the [register comparison](../v11_qualification_reuse/README.md)
for the scope of existing evidence. The first eight changes cover the
README, source checks and tests, project boundary, native inventory and
two Rust files for test observation. The final two paths bind the
successor manifest and its review record. The original structural reader
reports 1,688 native inventory paths and HOLD_NO_GO. Every expected hash
was computed from the named candidate or read from its own records.
There is no independent authorization in this result.

## Reproduce

Run `python3 -B verify.py` from this folder to check the retained
[identity projection](identity.json). With both Git identities and
all tracked objects available, append `--repo REPO` to recheck the full
tree listing, changed paths, tracked sizes and merge parents.

To regenerate the two observations, use a complete checkout and a log
directory outside it. Run the preflight with `--audit` for each detached
identity. Run the original `scripts/ci/verify_ci_source.py` with
`--kind head --expected-head HEAD` or
`--kind prospective-merge --expected-head HEAD --expected-base MAIN --expected-merge MERGE`
before and after each group. Preserve JSON as `LANE-start.json` and
`LANE-end.json`, with LANE equal to head or merge. For each of the
three modules run `python3 -B -m unittest discover -v -s scripts/ci -p MODULE.py`
and retain combined output as `LANE-MODULE.log`. At the head, retain the
following command's JSON as `structure-full.log` and the preliminary
head result as `structure.log`.

```sh
python3 -B scripts/ci/check_pq_current_source_successor_v11.py --root . --expected-head 66585be5b018df47fcc005ea9cb9ef544dd3e88d --expected-tree d21ed868cdca076817ba0cdb8f004fd1bcda58ed --expected-manifest-sha256 a1311ff2aef59121b3c835bd85e587a9f7e07f697276489b95d02c72ae140e46 --expected-review-sha256 f13a11f03a11f7c6b34092a6fa1340d18afaa57cd675044f9d0a9eee3b9b7d17 --expected-current-delta-sha256 c330312744cb4ab05664f98c9b091e9968d6192dbb14fbf78921b2218cd449b0 --structure-only
```

Project these logs with `python3 -B verify.py --repo REPO --project LOG_DIR`.
The projection keeps each exact method name, suite time and original
transcript digest, excluding temporary test paths. New times and log
digests can vary. The tree and method identities are reproducible.
