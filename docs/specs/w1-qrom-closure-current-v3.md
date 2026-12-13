# W1 QROM current closure V3: explicit source and completion migration

This owner is a current-source observation and named-completion gate. Its
success does not qualify W1, a QROM theorem, post-quantum signatures, a proof
producer, consensus admission, or a deployment.

## Reason for a new owner

At the reviewed source `8339b71d499afcec43d5f00c40037da8e3b4cae4`, the
preceding lifetime owner correctly refuses the changed crypto manifest and
workspace lock. Its historical survey also has the semantic ML-DSA `0.1.1`
predicate. The separately reviewed [lifetime V3 observation](w1-lifetime-current-source-v3.md)
explicitly moves that one predicate to `0.1.3`, retains all other survey and
ledger semantics, and verifies its selected inputs against the executed Git
source. This is more than refreshing two source hashes.

The original current closure collector, 110-name roster, lifetime V1/V2
readers and contracts, their test files, and retained historical observations
are unchanged. Their actual refusals are preserved. In particular, V3 does not
turn the prior source's 96 completed names and 14 unstarted names into a
110-name success.

## Complete current denominator

The new [required roster](../../config/pon/w1-qrom-closure-current-required-tests-v3.json)
has seven suites in their original order:

| Suite | Current required names | Relationship to predecessor |
|---|---:|---|
| Lifetime observation V3 | 19 | All 14 semantic cases mapped, plus 5 explicit V3 boundaries |
| Composition budget | 16 | Original file and IDs unchanged |
| Joint oracle diagnostic | 10 | Original file and IDs unchanged |
| Semantics audit | 22 | Original file and IDs unchanged |
| ZKR artifact audit | 9 | Original file and IDs unchanged |
| ZKR control ID audit | 8 | Original file and IDs unchanged; includes native C/OpenMP KATs |
| Current closure controls V3 | 31 | Versioned copy, preserving every original method and assertion purpose |
| **Total** | **115** | **19 + 65 + 31** |

The initially proposed description “96 tests remain unchanged” is incorrect:
31 of those tests directly consume the old current workflow, collector, and
roster. They therefore require an explicit new namespace and mapping. Only the
other 65 tests retain their original bytes and IDs. The new
[migration profile](../../config/pon/w1-qrom-closure-current-migration-v3.json)
maps every preceding ID; the roster is checked against the actual unittest
loader. A skipped, missing, extra, duplicate, expected-failure, or incomplete
name cannot satisfy the collector.

Eight additional routing controls run in a separate workflow step. They are
not added to the 115-name denominator. They check the actual current workflow,
the exact limited transformation back to its reviewed predecessor, retained
historical bytes, the full loaded roster, the three baseline callers, trigger
coverage, and unchanged historical semantics correspondence.

## Workflow identity and preservation

The [closure workflow](../../.github/workflows/pon-w1-qrom-closure.yml) retains
the entire fixed `closure-historical` job and its immutable source. The current
job still has `head` and `prospective-merge` contexts, exact checkout identities,
full tracked-source records before and after execution, original project
preflight, original 20-minute job budgets, and failure-retaining artifact upload.
The current artifact and completion schemas explicitly identify V3.

Current named `run`/`check` commands use the new collector. The lifetime report
uses the actual Git-bound V3 CLI with the workflow's expected source. Completion
requires its selected-source HEAD and tree to match the full workflow source
record. Both the original V1 historical refusal and the prior V2 current refusal
are executed and retained under their own identities. Neither refusal is
relabelled as an observation success.

The original `check-semantics` command remains owned by the unchanged preceding
collector. Its two reviewed verifier/zkVM lock hashes and all other field
comparisons remain exact. Every other original scientific reproduction command
and comparison remains in the workflow. New 3.1 workspaces must use new paths;
this migration does not approve changes to those two historical locks.

The three baseline owners `ci_job.sh`, `check_ci_contract.py`, and
`test_ci_contract.py` explicitly migrate the same lifetime test, reader, and
closure test commands. Other commands, ordering, failure policy, and budgets
are unchanged. The whole repository-truth lane is not executed by the local
source controls and is never substituted with a passing fixture.

## Evidence boundaries and integration gates

The isolated controls use real source bytes and real temporary Git fixtures.
Their fixture reports are explicitly synthetic consumer inputs; they do not
prove that a candidate commit or prospective merge completed Hosted CI. The
ZKR class uses the existing compiler and the original finite C/OpenMP tests;
those tests are native arithmetic observations, not Python-only evidence and
not a new W1 proof or recursive-program execution.

Before current integration can be accepted, the combined change requires its
reviewed current source map, original preflight, a committed source identity,
and fresh full-source Hosted observations in both current contexts. Historical
source successes, the old failed current gate, and local synthetic Git fixtures
cannot supply any of those missing observations. All consensus, production,
post-quantum, and complete-W1 qualification flags remain false or unknown.
