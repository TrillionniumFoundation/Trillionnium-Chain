# Complete Worker decisions, task state and clock composition

[`qualify_clock_composition_v3.py`](qualify_clock_composition_v3.py) qualifies the
current complete Worker decision profile with the existing task-state owner
and two separate clock objects. Its report schema is
`trnm.worker-decisions-complete-clock-state-composition.v3`.
It selects Cargo features `worker-decisions-candidate,worker-task-state-candidate`
and both profiles, `TRNM_WORKER_DECISIONS_PROFILE=selfhost` and
`TRNM_WORKER_TASK_STATE_PROFILE=selfhost`.

The formal ordinary reference must have schema
`trnm.worker-decisions-complete-retry-markdown-audit-consumer-qualification.v5`.
Its reviewed report SHA256, exact published Git commit, complete source maps,
published native archives and actual execution observations are inputs to this
composition. The older entries and historical reports retain their original
scopes and identities.

## Reference admission and source ownership

A reference `PASS` requires both ordinary modes, their complete three-suite
rosters and execution records, strict Clippy, workspace formatting, successful
command records, unchanged sources and unchanged native inputs. All selected
test additions and retained retry, diagnostic, terminal, numeric, journal and
clock comparisons remain required. A count or filtered run cannot replace the
complete ordered roster.

The reference source-before and source-after maps must equal current source
identities and the blobs read from the supplied exact Git commit. Source names
are canonical repository-relative paths. Missing required sources, changed
bytes, undeclared paths, abbreviated revisions and another commit's content
fail this binding. The original-source recovery receipts also agree, including
the two-layer audit recovery preserving the original converter, whole original
module and original Markdown renderer.

Decisions and clock manifests, native-before/native-after maps, installed
publication bytes and the source closure are cross-checked before archive use.
Archive identities come from these bound inputs. An old composition's fixed
archive cannot replace the current publication. Task state retains its
independent publication and object checks.

## Full archive ownership and executable roles

The decisions archive always contains all 14 objects. The ordinary Worker may
omit the retained scalar retry-policy symbol because its caller uses the full
attempt-transition consumer. This optional executable symbol does not make its
archive member optional.

| Artifact | Decision objects required | Scalar retry policy | Additional owners |
| --- | ---: | --- | --- |
| Published decisions archive | 14 | Required | State and clock remain separate archives |
| Ordinary Worker executable | 13 | May also be retained; its full bytes are checked if present | One task-state object and two clock objects |
| Worker unit-test executable | 14 | Required | One task-state object and two clock objects |

The required decisions are model output, assigned eligibility, workflow
templates, diagnostic truncation, acknowledgement flush, terminal cleanup,
numeric retry configuration, transaction attempt transition, audit reputation
projection, LLM attempt transition, active Markdown table tokens, Markdown cell
fragments and the six-column reputation fragment. The archive and unit harness
also contain the retained scalar retry policy.

The full manifest is compared with the formal unit-test observation. An
ordinary 13-object inspection cannot replace the 14-object archive check.
Unknown symbols, duplicate owners and accepting a missing policy under a unit
role fail. If ordinary linking retains the policy, its complete text still
matches the admitted object.

Cargo build-script events must select each package's exact cfg set and link
exactly three declared archives. Decisions and clock use content-identified
link names; task state keeps its declared name. Existing staged bytes are read
again and compared. Compiler-artifact events must identify the actual Worker
source, target kind, private target path, test role and both required features.

Complete native text and the bytes reached by executable load mappings are
checked. The pure decision library keeps its zero-import and zero-relocation
contract. Separate clock objects retain their declared platform call edges.

## Actual execution required

The composed build supplies the real ordinary Worker and all three original
test artifacts. Each discovered test roster equals the full selected roster
from the formal v5 reference, then every case runs without filtering. The unit
harness is inspected with its explicit unit-test role; ordinary binaries use
the ordinary role.

The same composed build must also supply:

- The retained 25 task-state and workflow CLI processes through the ordinary
  Worker.
- All 52 original clock requests through the actual crate-root observer, with
  exact values or panic payloads and one acquisition per request. Each result
  agrees with both formal ordinary modes.
- Eight actual `export-audit` invocations: JSONL and Markdown for mixed,
  all-excluded, empty and oversized journals. The inputs, both complete export
  files and their index files equal the corresponding output from each formal
  ordinary mode. The oversized case includes a text cell over 1 MiB and a
  multirow Markdown report over 2 MiB with exactly one header.

Strict Clippy and formatting remain required. Source, archive, reference and
executable identities bracket the execution interval. Original command streams
and failures are retained. A failed interval cannot become successful by
omitting an observation or reducing a roster.

Evidence-integrity controls inspect mutations in memory. A negative control
passes only for its exact intended refusal diagnostic. An unrelated exception,
a different diagnostic or acceptance of changed evidence fails. Mutated Worker
images are never executed.

## Validator controls and full qualification

Run the focused parser controls after project preflight:

```bash
python3 -B -m unittest -v hia.tests.test_worker_complete_clock_composition_v3
```

These tests use labelled synthetic metadata, temporary Git objects, temporary
archive files and deterministic audit inputs. They test actual validation
functions and reopen changed files. They do not run Cargo, a compiler or the
Worker, and their fixture outputs are never execution evidence. The tests cover
schema and source binding, exact commits, reduced rosters, archive tampering,
cfg and feature omission, artifact role confusion, full audit byte comparison
and rejection for an unrelated error. Passing them does not produce a composed
Worker qualification.

For an actual interval, use the complete formal v5 evidence and exact published
source commit with distinct private output, Cargo target and temporary paths:

```bash
python3 -B -m hia.platform.worker_decisions.qualify_clock_composition_v3 \
  --output "$TRNM_COMPOSITION_OUTPUT" \
  --target-dir "$TRNM_COMPOSITION_TARGET" \
  --temporary-dir "$TRNM_COMPOSITION_TMP" \
  --reference-qualification "$TRNM_FORMAL_V5_QUALIFICATION" \
  --reference-report-sha256 "$TRNM_FORMAL_V5_REPORT_SHA256" \
  --reference-commit "$TRNM_PUBLISHED_V5_COMMIT" \
  --reference-clock-native "$TRNM_FORMAL_V5_CLOCK_NATIVE"
```

The environment names above are explicit input placeholders. No report or
archive identity is inferred from a newer unrelated run. Publication of this
driver and its parser tests does not claim a completed composition interval,
whole-Worker native ownership, activation or retirement of the retained package.
