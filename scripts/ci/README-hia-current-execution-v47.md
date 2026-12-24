# V47 recovery digests in current consumer execution

This is an additive execution authority for the existing four generation
features. It admits the V47 recovery-context and recovery-checkpoint entries in
the current Rust carriers and requires the complete boundary library suite.
The V45 authority, runners, controls, receipts and workflow retain their original
bytes and meanings. A historical result cannot qualify this source interval.

## Scope

The Cargo input and graph authorities remain V8 and V42. Their manifests, lock
file, four feature axes and registry identities are unchanged. The axes remain
`verify`, `dispatch`, `payment` and `settlement`; recovery does not add an axis.

There are 31 unique contexts: one current default and all 15 nonempty feature
combinations on both Direct and Selfhost. Public CI divides them into five
groups. Every group independently executes a fresh default and six native
contexts, producing 35 actual context executions. Only a successful independent
join of all five groups can qualify all 31 unique contexts. An individual
context observation or a group keeps the full-scope flags false.

Every context builds, lists and executes three complete unit-test libraries:

| Library | Cargo package | Required test profile |
| --- | --- | --- |
| M12 | `trnm-service-settlement` | `opt-level=0`, debug information 2, assertions and overflow checks enabled |
| Node | `trnm-pon-node` | `opt-level=3`, debug information 2, assertions and overflow checks enabled |
| Boundary | `trnm-generation-prepare-boundary` | `opt-level=0`, debug information 2, assertions and overflow checks enabled |

The runner executes each test binary without a name filter. Its complete
registered and ignored rosters are retained. Selected tests must be present and
active, previous default tests must remain, and native selection may not change
the original ignored roster. The join replays actual Cargo JSON, all raw named
test results, exit status and exact command arguments. Multi-feature registries
must equal their selected singleton union for all three libraries.

Selected native contexts require the V44 readback and V45 checkpoint components
and both V47 symbols:

- `trnm_g47_recovery_context`
- `trnm_g47_recovery_checkpoint`

M12 and Node keep the complete exact selected native symbol roster. Boundary
tests must contain both recovery entries and may contain other entries from the
selected native roster; an unselected or nonglobal entry is refused. All three
actual test binaries must be unstripped x86-64 ELF PIE executables with an
interpreter. A shared library cannot substitute for a Cargo test executable.

The frozen common test roster includes nine M12 V44 readback tests, nine M12 V45
checkpoint tests, five M12 V47 recovery tests, five Node V44 tests and the V47
boundary allocation-refusal test. These are required within complete library
executions, rather than run as a filtered replacement for those libraries.

## Recovery digest evidence

The existing V47 producer compiles the retained HIA context and checkpoint
programs. Its authority fixes source, composition, ABI and original domain
bytes. This route neither changes their algorithms nor treats archive creation
as native execution.

Each group runs a fresh V47 native qualification for both backends. The context
role performs 1,072 actual calls and the checkpoint role performs 889 actual
calls per backend. The independent Python `hashlib` oracle covers every
single input bit, binary data patterns, typed maximums, sequence endianness and
overflow, extent refusals, and output/work sentinels. The result retains all
3,922 raw case rows across both backends. The join reconstructs and compares
every observed row against the oracle and rejects omitted, reordered, altered,
duplicate-key or nonfinite data, including a coherently rehashed wrong stream.
That component result expressly does not claim original Rust execution or
consumer integration.

Each selected Cargo invocation must retain both recovery receipts in the same
native-output cohort as the other selected components. Their actual raw object,
normalized object and deterministic archive must match the fresh executed
component byte identities. The independent V47 archive reader then recompiles
the pinned HIA source, replays symbol normalization and archive creation, and
compares the complete receipts and artifacts. It runs eight refusal controls
per recovery role and never executes altered data. Only the known output-path
arguments are relocated when comparing otherwise exact receipts.

Both complete recovery object texts and every actual relocation destination
are checked against all three actual executed library images. Selfhost may
resolve calls inside the object and contain zero link-time relocations; those
static displacement bytes are still included in the complete text comparison.
The route does not invent a relocation to increase a control count. The join
repeats object-to-image checks using the retained actual ELF bytes, without
extracting an archive path or rebuilding Rust.

The source interval captures all current source, imported reader inputs, actual
compiler dependencies, fixture inputs, native tools and locked registry bytes.
An omitted or changed required input invalidates qualification. Before releasing
a completed context's private rebuildable target, the runner retains all three
executables, native outputs, dep-info and build logs and verifies every retained
copy. Failed or partial contexts keep their original target and evidence.

## Entry points

Run the source and admission controls from the repository root:

```sh
python3 -B scripts/ci/test_hia_current_execution_scope_v47.py -v
python3 -B scripts/ci/test_hia_generation_current_consumers_v47.py -v
python3 -B scripts/ci/test_hia_generation_current_join_v47.py -v
python3 -B scripts/ci/test_hia_generation_current_observation_v47.py -v
python3 -B hia/platform/generation_recovery_digests_v47/test_source_integrity.py
```

These controls use synthetic refusal records and source inspections. Passing
them does not execute or qualify the current native consumers. The actual route
is `.github/workflows/generation-recovery-digests-v47.yml`, using the independently
prepared V8/V42 input receipt and the exact triggering commit:

```sh
python3 -B scripts/ci/run_generation_current_consumers_v47.py \
  --inputs /tmp/current-inputs/inputs.json \
  --expected-head "$EXPECTED_HEAD" \
  --output /tmp/current-v47-execution --group all
```

The output must be fresh and outside the checkout. Public matrix jobs use their
declared short `/tmp/gc47-...` paths so actual Unix socket paths retain their
original capacity. The join takes the exact five archived groups and original
workflow run/attempt identity. It refuses context-only, incomplete or historical
receipts and never promotes a partial run to full qualification.

Neither source controls nor a V47 consumer success claim whole-chain HIA
completion, original funded/PQ profile qualification, execution of ignored tests,
or production activation. Those fields remain false.
