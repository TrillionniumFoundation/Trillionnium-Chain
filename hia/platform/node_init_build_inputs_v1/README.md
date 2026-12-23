# Required C inputs and explicit Node qualification

This additive policy retains the frozen Node14/15 publisher, source reader,
controller and qualifier bytes. It introduces an explicit checked-in current
qualifier at `hia/platform/node_init_build_inputs_v1/qualify.py`. Its result
schema is `trnm.node-init.build-input-initialization-qualification.v1`; an old
Node15 result is never accepted as a result of this new entry.

The reviewed build owner remains `trnm-sqlite-io-boundary/build.rs`, with
package-root `unix_layout_witness.c` as an unconditional input. Unknown owner
bytes, absent or changed C bytes, and missing policy files are refused before
dispatch.

## Sources, publication and retained preparation

The policy freezes all 13 ordinary Python helpers in the actual Node14/15
census and both store-inverse files. Its own closure has nine files:
`build_inputs.py`, `controller.py`, `c_builds.py`, the new `qualify.py`,
`c_build_fixture_v1.json`, this README, `hia/tests/test_node_init_build_inputs_v1.py`,
`hia/tests/test_node_init_build_inputs_qualifier_v1.py`, and
`hia/tests/test_node_init_c_builds_v1.py`.

The original publisher is invoked as a fresh Python CLI process. Mandatory
`--caller-source` arguments reach its existing `prepare(..., additional=...)`
path. Both current and embedded `prior_three_manifest.caller_sources` must
contain C and all nine policy files, with matching identities. The old
publisher keeps its parent validation, archive/member pins and installer
checks. No manually edited source metadata substitutes for actual generation.

The installed publication must have these bindings before preparation.
Preparation invokes the original controller and preserves its complete plan
unchanged. Its old qualifier pathname describes the retained command plan and
source contract; the old qualifier is not the current execution route.

A separate `policy-prepared.json` binds that legacy plan, source contract,
Python executable, source snapshot, and explicit `current_execution`.
The current execution has exactly the retained argv except for the checked-in
qualifier pathname. Its entry identity and distinct result schema are bound.
The new outer `plan.json` points to this controller's `run`. Use that plan.

## Terminal acceptance and actual current execution

Run first requires preparation's final `policy-result.json` to accept the
complete source/tool/publication interval and the same prepared identity.
A plan left behind by a failed final preparation check cannot authorize run.
The prepared record binds the terminal path, and the terminal receipt binds
the prepared identity, without a hash self-reference.

Run verifies the legacy plan against the exact frozen old qualifier and
contract/output. Independently it verifies the current execution against the
new entry's current source identity. Only the latter argv is dispatched.
There is no schema fallback, legacy-executor fallback or runtime monkeypatch.

The current result's exact five-field `executor_provenance` names the current
entry/source, retained entry/source, and
`historical_acceptance_reused: false`. Its actual full source contract must
contain the bootstrap policy-source snapshot. The outer reader checks this
provenance and accepts only the current schema. The old schema has a separate
reader used for historical evidence.

The new checked-in qualifier retains the original 43 commands, command
deadlines, tests, features, archive checks and source intervals. Its limited
resolver change treats repeated references to the same canonical native
archive path as one candidate, after each input passes the original path and
regular-file checks. Distinct candidate paths remain ambiguous even when
their bytes match. Cargo events and raw build-script output are preserved.
The original Node15 helper is not modified or credited with this behavior.

Acceptance requires the current qualifier's actual PASS, all 43 exact labels
and successful terminal records, the original functionality counts, its
complete source interval, and the outer interval. A failed command cannot be
hidden by a passing source check. The outer report distinguishes
`current_native_qualification_attempted` from the retained old qualifier,
which it does not execute. Raw streams and all result files remain in the
new external output directory. The retained `legacy-run` output-directory
name does not change the new entry identity or result schema.

Fresh Python processes cannot reuse the caller's legacy `sys.modules`.
PYTHON startup overrides are removed, user site packages are disabled, and a
new external import-cache prefix plus no-bytecode-write setting avoids
borrowing checkout caches. This is Python bootstrap isolation, not a claim
of isolation from a malicious host. The original Cargo/Node environment and
all inner deadlines are retained; no new outer timeout replaces them.

## Required actual C build evidence

The v2 outer result is `trnm.node-init.build-input-closure.v2`; preparation and
plan records also use their v2 schemas. The current qualifier's distinct v1
schema is retained. The stricter outer result requires its real 43-command
PASS **and** all eight C-producing builds qualified **and** the final complete
source/tool/input interval. Earlier outer results are not promoted.

`c_builds.py` only reads the existing default/selected ordinary, unit,
integration and strict-Clippy outputs. It starts no product command. Each
observation binds the original successful command/stdout, unique boundary
Cargo event, independent role target, three exact C cfg/fence/amalgamation
markers, absence of UNQUALIFIED, actual C archive and exact captured bytes.
Each mode's derived metadata must equal the complete JSON of its original
metadata command, whose successful receipt and raw stdout are also bound.

Original stdout, build-script output, metadata and archives are read again
before the C report completes. Their identities and all capture identities
are then held through the outer final check. Captures are fresh and external
to both source and native input trees. The current result file itself is also
held. An input/capture change after the C check prevents outer acceptance.

C observations run even when current execution fails, retaining FAIL and
NOT_REACHED records without replacing the original execution error. Inner
qualification and the C report remain separate. The final result exposes
`all_eight_c_qualified`, `c_build_inputs_interval_unchanged` and
`complete_input_requalification_accepted`; the latter is true only after the
final checks. `general_sqlite_bounded_api_qualified` remains false. This is
not acceptance of the general SQLite API.

## Commands for an integrated, reviewed checkout

These commands can generate/install artifacts or execute native qualification.
They are separate from the finite Python test commands below.

```bash
python3 hia/platform/node_init_build_inputs_v1/controller.py publication \
  --root /absolute/reviewed-checkout --output /absolute/new-publication \
  --compiler /absolute/pinned/native-compiler.elf

# Replacement installation also uses the original checked prior receipt:
python3 hia/platform/node_init_build_inputs_v1/controller.py publication \
  --root /absolute/reviewed-checkout --output /absolute/new-installation \
  --compiler /absolute/pinned/native-compiler.elf --install \
  --expected-existing /absolute/original-installer/result.json

python3 hia/platform/node_init_build_inputs_v1/controller.py prepare \
  --root /absolute/reviewed-checkout --output /absolute/new-policy-plan \
  --run-output /absolute/new-policy-run \
  --environment-json /absolute/original-environment.json
```

After review, execute the exact `run_command` in the new outer plan.
The source contract retains its original v1 format; no new field is injected
into the old exact-field manifest. Archive/object/hex pins, Cargo features,
source owners, inverse contracts and all legacy helper bytes remain intact.
Changed source or Python identity requires fresh preparation and publication
bindings as applicable.

## Finite Python verification

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B \
  hia/tests/test_node_init_build_inputs_v1.py -v
PYTHONDONTWRITEBYTECODE=1 python3 -B \
  hia/tests/test_node_init_build_inputs_qualifier_v1.py -v
PYTHONDONTWRITEBYTECODE=1 python3 -B \
  hia/tests/test_node_init_c_builds_v1.py -v
```

The source-policy suite uses real frozen source bytes, C and the committed
manifest. A recovered partial fixture may be selected with
`TRNM_NODE_BUILD_INPUT_FIXTURE_ROOT`; frozen file identities are checked.
Added C/policy caller entries, prepared receipts and current-result metadata
inside temporary test fixtures are synthetic inputs, not generated
publication or native acceptance evidence. Production dispatch is intercepted
before process creation, with a Popen blocker for every source-policy test.
The old publisher's pure caller-selection function is exercised directly.

The committed historical 43-command transcript is only a reader fixture.
Its historical PASS does not qualify the current entry. Resolver tests read
ordinary build/archive fixtures and call the limited checked-in resolver;
they do not execute Cargo, a Node or the complete qualifier.

The C suite defaults to the committed `c_build_fixture_v1.json`: base64/zlib
of all five complete recovered raw files, totalling 2,214,098 bytes. Its
decoder bounds the input, encoded/compressed data and expanded output,
requires the exact roster, sizes and SHA-256 values, and refuses duplicate
JSON keys, incomplete streams and trailing data. No private path or
environment variable is required in an integrated checkout. An optional
`TRNM_NODE_C_OUTPUT_FIXTURE_ROOT` may select separately recovered raw files,
but only with the same five complete identities and bounded reads. Neither
mode skips a test or substitutes smaller data.

The suite maps copies of one real build into temporary role slots for predicate
controls; that is not evidence of eight executed builds. Its route tests
intercept the subprocess boundary and explicitly mark synthetic current
metadata. The original files and all real Cargo rows remain unchanged.

Finite Python results are not an a04 result, publication or product
qualification. Actual generation/installation, full-source admission and
all 43 native commands remain required on a final integrated HEAD.

## Deliberate limits

This declaration covers one reviewed local build-owner version, not arbitrary
Rust dataflow or every possible C toolchain input. A build.rs change requires
a new input review. Registry SQLite inputs remain checked by the unchanged
build owner. This adds no SQLite API, model efficacy, consensus, whole-Node,
research or production-activation acceptance.
