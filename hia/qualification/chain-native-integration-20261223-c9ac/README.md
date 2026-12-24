# Current native integration repository controls

The unchanged project-boundary, source-integrity and integration-push control
modules pass all 84 tests. The complete raw streams and original result are
retained alongside the initial failed attempt.

The first attempt reports 17 import errors among 72 discovered tests because the
tracked process-owner module was omitted from this sparse working checkout.
Its exact current Git blob was restored; the unchanged command then discovers
and passes the full 84-test roster. No control was removed or changed.

The migration observation accounts for 1,115 HIA sources, 558 kernel units,
257 foundations and all 26 original packages. All nine whole-chain gates remain
open. Its compiler qualification fields describe retained historical compiler
evidence, not a new compiler execution in this run.

## Commands

```sh
bash scripts/project-preflight.sh
PYTHONPATH=scripts/ci:. python3 -B -m unittest \
  scripts.ci.test_project_boundary \
  scripts.ci.test_ci_source_integrity \
  scripts.ci.test_integration_push_source -v
python3 -B hia/tools/check_migration.py
```

The copy receipt records exact original locations and file hashes. Package,
native-object and ordinary-consumer observations are retained in the separate
Worker and Node qualification packages.

## Corrected Selfhost ABI review

The production byte-entry builder admits only the fixed Selfhost
`f0(readbuf, mutbuf, mutbuf) -> u32` contract. The high-word ABI status
convention belongs to the Direct backend. All 32 inspected Selfhost exports
have the same complete 78-byte wrapper and return the Core result slot.
The earlier hypothesis that 29 existing u32 declarations truncated a
production packed status was withdrawn; that patch is excluded.

The [producer admission](../../tools/toolchain.py),
[per-object inventory](abi-review/all-32-producer-abi-inventory.json),
[review disposition](abi-review/review-disposition.json) and
[original correction note](abi-review/ABI_CONTRACT_REVIEW.md) preserve the
actual source, object evidence and correction. Earlier high-word injection
observations describe a stipulated mock protocol; they do not establish a
production Selfhost defect. The new Worker format boundary follows the
actual u32 contract and retains illegal-result and mutable-buffer controls.
The Node NDS1 public u64 status is a separate hand-written transport contract.

## Final frozen-source repository check

The unchanged 84-test command was executed again after the new consumers,
Selfhost contract correction and corpus-pin refresh were frozen. It passed
in 6.515 seconds including process startup; all explicitly watched source
files were identical before and after execution. The final preflight and
migration inventory also passed. The raw final streams and watched-file
identities are retained in [the final result](final-repository-controls-result.json).
All non-pin fields and all existing pin keys in the source corpus remain
unchanged; exactly six existing pin values record their actual new blobs.

Local attributes retain the original bytes of captured logs and disassembly
and omit whitespace lint only for those data files. Source, tests, Markdown
and JSON retain their normal checks.
