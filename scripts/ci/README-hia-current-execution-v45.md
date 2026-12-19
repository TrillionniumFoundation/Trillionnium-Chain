# Current readback and checkpoint execution scope V45

This authority adds the current GC45 checkpoint carrier to every existing
native consumer selection. It keeps inputs.v8, the V42 Cargo graph, the four
feature axes and all 31 unique contexts. The complete preceding V44 execution
authority, runner, join, controls and retained-profile adapters remain separate
files with their original bytes. Their earlier reports retain their original
source and execution scope.

## Required execution

The default context contains no native generation entries. Every nondefault
context requires both common components below, in addition to the existing
prepare, local-mutation, checked-fold and explicitly selected coordinators.

| Common component | Actual entry | Actual Cargo output | Required M12 cases |
| --- | --- | --- | --- |
| GQ44 record readback | `trnm_g44_readback_step` | `readback-v44/libtrnm_generation_readback_v44.a` | All nine `native_readback_v44` tests |
| GC45 recovery checkpoint | `trnm_g45_checkpoint_step` | `checkpoint-v45/libtrnm_generation_checkpoint_v45.a` | All nine `native_checkpoint_v45` tests |

The existing five `native_readback_v44` Node tests remain required. They exercise
the V3 owner, whose constructor and action transitions call the public
`recovery_checkpoint_v3` method. The signed-history/cold-recovery cases compare
the physical checkpoint with the external signed point. The current source
scope includes that Node owner call site and the public M12 dispatch, so their
bytes are bound to the same actual interval as the new carrier. These source
relationships do not establish that a Node test has executed.

The feature axes remain `verify`, `dispatch`, `payment` and `settlement`.
Payment retains GP41 recording and GR43 reobservation; settlement retains GS42.
Each of the 15 nonempty feature combinations runs under Direct and Selfhost,
with one default context. The five group jobs each execute a fresh default
plus six native selections. The join requires all five named groups, identical
actual source and tool domains, and the exact union of selected test registries.
A single-context observation always keeps full qualification flags false and
cannot enter the five-group join.

Each context retains the original unfiltered M12 and Node library execution,
the original ignored census, strict all-targets Clippy, and the original Cargo
profiles. The profile reader requires debug information level 2 as well as the
original optimization, assertions and overflow settings. Test status parsing,
short temporary-root/socket preflight, raw command evidence, actual dependency
information and before/after source/registry intervals are unchanged.

## Current entry points

Use a clean checkout at the exact intended commit, the pinned genuine Hepta
checkout, and fresh short evidence/runtime directories outside the producer.
The unchanged inputs.v8 prepare validates the actual current source, compiler,
Rust toolchain and locked registry.

```bash
CHAIN_HIA_HEAD="$(git rev-parse HEAD)"
CHAIN_HIA_EVIDENCE=/tmp/gc45-run01
CHAIN_HIA_RUNTIME=/tmp/gc45-input01
CHAIN_HIA_HEPTA=/absolute/path/to/pinned/Hepta
mkdir -m 700 "$CHAIN_HIA_EVIDENCE"
python3 -B scripts/ci/hia_exact_ci_inputs_v42.py prepare \
  --root "$PWD" --hepta "$CHAIN_HIA_HEPTA" \
  --expected-head "$CHAIN_HIA_HEAD" \
  --output "$CHAIN_HIA_EVIDENCE/inputs" --inputs "$CHAIN_HIA_RUNTIME"
python3 -B scripts/ci/run_generation_current_consumers_v45.py \
  --inputs "$CHAIN_HIA_EVIDENCE/inputs/inputs.json" \
  --expected-head "$CHAIN_HIA_HEAD" --output "$CHAIN_HIA_EVIDENCE/current" \
  --context selfhost-payment
```

This scoped command executes a fresh default and the complete Selfhost payment
M12/Node libraries, strict Clippy and the GP41/GR43/GQ44/GC45 object readbacks.
It uses the same full-library implementation as the group jobs. Its success
status is
`CURRENT_V45_SELECTED_CONTEXT_WITH_COMMON_READBACK_AND_CHECKPOINT_PASS_NOT_FULL_QUALIFICATION`;
the report keeps all complete-route flags false. Each attempt needs a new output
directory, and earlier failed outputs remain evidence.

For a full single-host run, omit `--context`; the default is `--group all`.
For the five-job run, use
`.github/workflows/generation-current-consumers-v42.yml`, whose Cargo authority
and artifact names retain V42. Its explicit commands call
`run_generation_current_consumers_v45.py` and
`join_generation_current_consumers_v45.py`. The join requires all five archives
from that same source, workflow run and attempt. The retained V44 commands and
reports cannot substitute for these V45 entries.

## Fresh native and machine evidence

The V45 runner executes both current common qualifiers anew on Direct and
Selfhost. GQ44 requires exactly 60 scenarios per backend; GC45 requires exactly
96. Success requires the exact component schema/status, literal successful
execution and interval flags, equal nonzero backend call counts, and captured
producer/observer sources belonging to the actual triggering snapshot. Earlier
native or original-Rust reports are not promoted into these new observations.

For each actual Cargo invocation, both common receipts must come from the same
boundary output as the retained fold/prepare objects. Raw object, normalized
object and archive hashes must equal those from the fresh component execution.
The source reader resolves repository-relative source names and component-relative
producer names in their proper domains. Independent machine readers verify
the archive member and complete text plus exact relocations inside each
actually executed M12 and Node ELF. Both common objects participate in the
existing corruption refusals of the retained V37/V39 profiles.

The final join replays retained raw commands and `.d` bytes, reconstructs the
exact compiled checkout and fixture source union, and independently repeats
archive/member/normalization/ELF checks. Missing or truncated dependency maps,
missing common archives, partial ELF observations and truthy substitutes for
literal booleans are refused. It also reconstructs the complete coordinator
receipt roster from the retained archive paths. Every reported invocation must
match that roster and its target manifest; both common components and every
selected coordinator must have the same Cargo output directories. A still
nonempty record list cannot omit an invocation. Completed target cleanup retains executed ELFs,
archives, dependency information, native receipts and raw logs before removing
only completed rebuildable targets.

## Separate report and source authority

The machine-readable authority is
`scripts/ci/hia_current_execution_scope_v45.json`; its helper checks the exact
reviewed document hash. It binds the unchanged Cargo authority, the retained
V44 readers and controls, the actual current native inputs, and the current
reader sources. Removing or altering any input prevents admission. An unfrozen
authority is refused.

The consumer report uses
`trnm.generation-current-consumers-public-ci.v45`; the final join uses
`trnm.generation-current-consumers-joined.v45`. A group or scoped observation
cannot set `current_v45_common_readback_and_checkpoint_qualified`. Only a
complete same-source run or a successful independent five-group join may set
that flag. The new join rejects old V44 schemas, statuses and scope documents.
Whole-chain and production-activation flags remain false.

The separately named V45 retained V37/V39 adapters preserve the entire previous
V44 adapter as an exact prefix of their declared source transformation. All
original a78 reference, OpenSSL/PQ, local/public/provider, workspace Clippy,
suite, comparison, machine-readback and deadline obligations remain. Their
required native additions are 45 M12 and 13 Node tests for checked bulk, and
56 M12 and 18 Node tests for verify. The additional common qualification does
not replace any original native command.

Source/refusal controls validate this contract; they do not qualify the complete
31-context route or any native consumer. Those obligations remain open until
fresh successful reports from the exact current source are admitted.
