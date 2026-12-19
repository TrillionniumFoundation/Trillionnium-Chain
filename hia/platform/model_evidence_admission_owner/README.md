# Native model evidence admission in the same private State

This component implements the contiguous tag24 candidate prefix, actual
model evolution admission, and original model_evidence_v3::admit stage.
It uses one native process and the existing private State / Value / View heap.
A successful reply is an intermediate contribution carrying model evidence.
The contribution is not inserted into the contribution namespace.

The native stage performs the original complete contribution-prefix checks,
real parent/model/update admission, source mapping and intake quota point read,
candidate/parent reload, four control-model reloads, complete integer inference,
record construction, duplicate evidence point read, quota increment, and evidence
record insertion in the original order. View observations and State mutations
remain observable through the existing owner API. An evidence refusal after
model admission preserves the model and update writes made by the original
function. No outer transaction rollback is claimed.

## Source and runtime boundaries

The wire command is opcode 32 under the existing MCP00001 frame. The helper
native_io.execute accepts evidence.stage histories; all legacy owner, query,
model.admit and candidate.stage operations remain available. The typed context
contains ordinary network, parameters, family, author and genesis bytes, plus an
ILF3 witness and ordinary diagnostic candidate limits. These fields do not
establish an installed configuration or authenticate an author.

The policy table is generated only from these original source files:

- config/pon/model-evidence-v3.json
- config/pon/model-evolution-v5.json
- config/pon/public-evaluation-model-evolution-v5.json
- config/pon/model-family-evolution-v3.json

The evolution-specific evaluation policy selection follows
Config::installed_with_model_profiles. Plan, policy and task hashes are derived
from those source bytes. They are not supplied as accepted caller facts.
The supported original configuration is the explicit development evolution
profile with legacy task selection and no external task-window owner.

One ELF contains four native code graphs and one read-only source policy table.
The complete artifact, including that table and the 4,096-byte adapter, remains
subject to the unchanged 1,048,576-byte cap. Every graph remains subject to the
unchanged 128-function compiler limit. The adapter copies only the bound table
into the existing private kernel scratch when the private evidence continuation
is active. HIA decompresses the table, maps sources, hashes the actual control
models, evaluates every dataset row, constructs full Values and computes hashes.
There is no runtime host model, score, digest, policy, or State proxy.

The record JSON writer follows a source-defined schedule over the fixed record
shape. Every changing field is read from the native constructed Value. Exact
unsigned canonical JSON, complete output Value bytes and digests are compared
with fresh original Rust output.

The block-parameter projection is the separately fenced
model_evidence_owner transform. It removes only unused block parameters and edge
arguments, preserving all defining instructions. The kernel explicitly selects
the complete prior SHA compressor already retained in the production source as
its fallback. Its whole function hash is checked before inclusion. Direct and
Selfhost comparisons cover complete scratch bytes, short-buffer partial writes,
traps, arbitrary state and K words, and streaming aliases. Frozen candidate,
model owner and public freeze sources are not edited.

## Qualification

Run the complete gate with an isolated evidence directory and Cargo target:

    python3 -B -m hia.platform.model_evidence_admission_owner.qualify \
      --output /absolute/evidence-directory \
      --target-dir /absolute/exclusive-cargo-target

The general-discovery wrapper is
hia/tests/test_model_evidence_admission_owner.py. It executes the same complete
gate and asserts its exact inventories. Set
TRNM_HIA_MODEL_EVIDENCE_ADMISSION_ARTIFACT_DIR to retain CI evidence at a chosen
external directory. A failed temporary run is retained and its path is printed.

Qualification compiles the complete original locked Rust crate, retains its
actual executable and required existing tests, and appends a test-only observer.
The observed handler fragment is a byte-for-byte contiguous slice of the
original tag24 body ending immediately before evaluation_exclusions. Original
production bodies, Cargo profiles and limits are unchanged.

The gate covers 280 legacy histories and 116 evidence histories. Original Rust
creates the control models, candidate models, hashes, scores and complete
records. Positive-gain probe inputs are ordinary bounded rank-two model updates;
their results are calculated independently by actual original Rust and actual
HIA. Five distinct updates alternate two known aliases of the same source and
exercise the four-intake boundary in one State and one View.

Evidence histories cover quota shapes and numeric types, arbitrary retained
siblings including Unicode and a large Value, missing control models, duplicate
evidence, quota/control/duplicate precedence, unknown sources, maximum heights,
partial writes after refusal, complete View patches and absence of final
contribution insertion. Private kernel controls run the same fresh material
through Direct and Selfhost, checking complete Values, canonical JSON, all
nonresult bytes, immutable table preservation and private scratch regions.
Native emitter controls and complete-artifact mutation controls enforce the
original cap, header sizes, graph extents, read-only table and source binding.

Every build, original execution and final gate retains before/after source
fences, actual subprocess streams, compiler/library identities and failure
artifacts. A passing component gate does not imply whole-CI success.

## Remaining handler boundaries

The stage does not execute public_evaluation::freeze, evaluator pinning, final
contribution insertion, outer transactional atomicity, installed configuration
authority, or a whole-node replacement. Full tag24 acceptance remains false.

The SHA controls preserve each native backend's exact trap contract: pinned Direct calls libc abort (SIGABRT 6); Selfhost emits ud2 (SIGILL 4). Within each backend the production and complete prior compressor observations match byte for byte, including the signal and partial scratch writes. Across backends on their common disjoint-span input domain, the complete memory, return value, ABI status and nonreturning trap status are compared; the different OS signal numbers remain recorded and are not claimed equal.

Alias observations also keep the actual entry contracts separate. Direct's borrowed-byte ABI rejects overlapping mutable ranges with exact ABI status 4 and no caller-byte changes; the raw stock Selfhost f0 executes these diagnostic overlaps. Both production/prior functions are compared with every byte and status within each backend. The 56 Direct alias refusals and 56 Selfhost overlap executions remain separate evidence, and no overlapping input is presented as an authorized public borrowed call. Cross-backend equality covers all 200 compression cases and four disjoint streaming cases per variant.

## Checked-in native sources

The five complete HIA programs owner.hepta, root.hepta, controller.hepta, kernel.hepta and emitter.hepta are the actual compiler inputs. Every build regenerates all five from the bound original closures and authoring files and refuses any byte difference before accepting the final image. The owner and root are unchanged block projections; the controller and kernel implement the evidence continuation; the emitter binds all four code images and the immutable policy table. Python runs only during source generation and qualification. The full wrapper also executes the frozen projection verifier's seven structural controls and eighteen actual original/projected/unsafe-negative native observations, plus five evidence-source integrity tests.
