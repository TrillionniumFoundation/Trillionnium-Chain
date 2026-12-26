# Document and procedure scope at the V10b candidate

The single development plan contains 15,973 lines. The module contracts specify an input, output, algorithm, commit rule, error field and limit for each of 39 operations. All 18 modules have a document and source references. All 25 explicit profiles use the source-binding evidence class. No module is marked integrated into the native product or independently accepted. There are zero registered ordinary product entrypoints. The implementation registry contains 23 native development owners, 7 native components with a reference caller, 5 pure components, 3 controlled experiments and 1 reference owner. An operation count gives no fraction of completed production work.

## Scope and identity

- The reference is [660e56d](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/660e56ddb933c9a30740599d86ea932d07dc6f5e).
- The [candidate tree](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c) has 42,511 paths. Its [authority](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/docs/architecture/TRNM_DOCUMENTATION_AUTHORITY_V1.md) points to the [plan](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md).
- [scope.json](scope.json) records added and modified files, byte counts and Git blob identities. The docs subtree increased from 401 to 490 files. Exactly 89 paths were added and 14 modified. Of those 103 paths, 49 are Markdown. No old path disappeared.
- The checker reads every document, checks the Git bytes of 697 direct inputs and parses 101 JSON documents. The 374 Markdown files contain 2,420 relative inline destinations recognized by the narrow parser. Every such destination resolves to a file or directory in the candidate Git tree. This measures path existence only. It excludes anchors, external URLs, reference-style links, code examples and complex Markdown. Archive content is counted by enclosing file. The scanner does not assess scientific validity or transitive dependency completeness.
- The original registry generator and applicability validator also passed on the pinned inputs. The latter explicitly returned false for both test execution by that checker and acceptance granted. The fresh run used a verified subset of the worktree. The checker was called at its validation function to avoid attaching any unrelated checkout identity.
- 574 distinct procedure test selectors and 315 distinct profile selectors overlap in 251 entries. The union contains 638 selectors from 110 files, 365 Python and 273 Rust. Counting the two tables separately double-counts the intersection. This census of declarations is separate from test results.
- [authored.json](authored.json) covers four original generators run in fresh directories. All 36 Q24 head files, the 19-case authored grading fixture, eight PFT files and one native Cell task encoding vector matched exactly. The Cell task generator also reads the pinned Cell oracle. These deterministic controls have no independent holdout labels, live execution authority or payment effect.

## Reproduction

Use a checkout containing both commits and the V10b working files at the pinned paths. Python 3.11 or newer and Git are required. The full command also executes the pinned validation modules. The four authored generators are separate. Neither command compiles a native program.

```sh
d="$PWD/tests/experiments/v10b_document_scope"
python3 -B "$d/test_scope.py"
python3 -B "$d/scope.py" "$V10B" --original > "$work/scope.json"
cmp "$d/scope.json" "$work/scope.json"
python3 -B "$d/authored.py" "$V10B" > "$work/authored.json"
cmp "$d/authored.json" "$work/authored.json"
```

When the materialized bytes are separate from the Git metadata, pass the original repository containing both Git trees as the positional argument and add `--root "$V10B"`. A matching Git blob is required for each named file. The offline unit tests check the retained tables, input checks and path parser. They do not substitute for rerunning the pinned scripts.
