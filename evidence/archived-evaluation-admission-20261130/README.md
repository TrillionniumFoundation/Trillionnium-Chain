# Archived evaluation admission consistency

Parent: `fac333f1ba9c0c376a0987f65bb2a8181a437130` (#1042), tree
`d52b633e616e02dd61d7ef61588fb47e6810ef32`.

## Defect and repair

The original archived reader accepted three local consistency counterexamples:
the frozen retention panel differed from the paired request, the frozen timeout
differed from that request, or the admission's CPU cap was one nanosecond while
retained measured CPU was 21,212,086,000 nanoseconds. Each probe rehashed local
archive declarations and wire payloads while retaining the original signature
bytes. No transaction was signed or dispatched. The old and new readers both
keep signature, payment, settlement and production authority false.

The repair reuses the original paired `check_inputs` relation and enforces a
positive integer CPU cap and a positive observed CPU cost at or below that cap.
Historical evaluation keeps its separate request schema. The exact cap boundary
continues to pass structural readback.

## Observed verification

| Check | Result |
| --- | --- |
| Exact new tests against original production reader | 17 methods; ten failed assertions across four new methods |
| Repaired focused evaluation suite | 17 methods pass |
| Complete original development discovery | 89 methods pass |
| Original named current/frozen metadata controls | 131 methods pass: 18 current and 113 frozen, no skips/errors/failures |
| Original current-source reader | 2,647 paths checked; HOLD and all false/null qualification values retained |
| Original project preflight | 26 packages pass |
| Patch application with whitespace errors forbidden | Pass |

All twelve original evaluation-test methods retain their ASTs. The current
source reader retains its AST except the two exact current-identity constants.
The sole plan retains its complete old bytes after the new prefix. The source
map retains 2,613 frozen pins, 60 replacement paths and 34 added paths; only the
plan's existing replacement and dependent map/union identities change.

The first metadata-runner invocation omitted the mandatory `--output` argument
and exited 2 before executing tests. Its raw streams remain in the archive
alongside the corrected complete run. The archived source preimages were read
from exact #1042 GitHub blobs. The local Git index initially came from #1035;
only the five reviewed postimages are publication inputs on the stated #1042
parent. The wider local checkout diff is not a publication patch.

## Evidence and reproduction

`RAW_EVIDENCE.tar.gz` retains before/after observations, full raw test output,
the complete 131-test named receipt, source preimages/postimages, the exact
patch, source manifest and the original consistency probe. `FILES.json` binds
every archive member and the whole archive. `RESULTS.json` records scope and
limits explicitly.

From the committed repository, run:

```bash
bash scripts/project-preflight.sh
python -B -m unittest discover -s scripts -p 'test_dev*.py' -v
python -B scripts/ci/pq_corpus_current_v2.py
python -B scripts/ci/run_pq_corpus_current_controls_v2.py --output /tmp/chain-admission-metadata.json
```

The final output path must be outside the source checkout and must not already
exist. Full original hosted gates must execute on the new commit. This component
repair does not establish native Cargo/Clippy results, a live independent-user
transfer, a production Hepta FinalUse, useful-learning reward, consensus credit
or production activation.
