# Current Worker source relation R4

This directory defines a new, source-only relation for Worker source at
`9dfb260cdc75f52349c7735296906bc46f695d33`, over the actual repaired producer
`2e9d8cf8e69eca6276708e19cb42994398a33b3b`. Its original native donor remains
`d7624f818394c5d365f5d610dbd125396aa3cf7d`. Existing admission functions, historical
pins, donor sources, and prior failures are retained without modification.

## Exact baseline and non-circular source binding

The published baseline is `2e9d8cf8e69eca6276708e19cb42994398a33b3b`, with sole parent
`9dfb260cdc75f52349c7735296906bc46f695d33` and tree
`4248173538975c7a5c5de9cb0f23a0ba3ad273ea`. Both complete trees and the exact two
historical corpus/plan objects are checked. No other baseline change is admitted.

This version changes exactly five paths: three namespace additions and two
source-binding files. The final sole plan is fixed before relation generation.
The current corpus is reconstructed from the exact baseline corpus by replacing
only that plan pin and adding exactly the three actual namespace Git blobs and
required paths. Its complete serialized bytes must match. Counts are 3,828 pins
and 3,732 required paths; all other metadata and false assertions are retained.
This acyclic construction avoids asking a relation to contain the digest of a
manifest that itself pins the relation. All five actual physical files join the
producer/candidate before-and-after intervals.

Frozen R3 and its original refusal remain unchanged. The baseline's original
staged and physical checks passed with `HOLD_NO_GO`; those observations do not
qualify R4 source execution, its native package or its runtime behavior.

## Construction and inverse

The gate executes the actual original V9 `preview` in a separate checkout of the
fixed donor. It validates all 23 resulting byte strings against the reviewed
relation. Thirty explicit byte edits across five mappings transport the current
changes into the selected source. Four mappings affect original Cargo, build,
main, and flush sources. The fifth updates the derived
`src/worker_journal_cas_v2.rs`, which `main.rs` actually selects under
`worker_ingress_replace_v2_hia`.

The derived journal is also constructed independently from the complete current
`worker_journal.rs` using only the original three import/cfg edits. Removing those
edits must restore the current journal byte for byte. This retains the current
directory synchronization, lock-release ordering, concurrent counter behavior,
and test source in the selected journal. Merely retaining the unselected ordinary
journal would not establish that relation.

The selected builder and its artifact directory use the new
`composed_native_current_r4` namespace. The Cargo feature is
`worker-composed-current-r4-candidate`; the existing composed profile value gains
the suffix `-current-r4`. The builder preserves the original nine roles, 49
objects, 116 globals, ABI rules, compiler identities, source checks, budgets, and
mixed-profile refusal. Its seven current original-file pins and three added
source inputs are explicit reversible changes.

The gate reverses every versioning and current-source edit, obtaining the exact
fresh original V9 payload. It then invokes the actual original donor `inverse`
and applies the fixed ordinary-source relation. All seven reconstructed current
originals must equal the actual current producer files. Inverse byte equality is
a source-construction property; it does not prove behavioral equivalence.

## Actual input binding

The producer must be a clean, separately committed checkout whose only tree
changes from the fixed repaired producer are this directory's three additions,
the exact sole-plan append, and its uniquely regenerated current corpus. Both
checkouts run their original project preflight. The gate binds the complete
current 306-file Worker/types roster and the historical 301-file roster to Git
entries and physical bytes, including all five added current tests. It binds the
16 ordinary inputs, original imported Python modules, donor preparation inputs,
and all 33 explicit Rust module paths. External module targets are read from the
actual current checkout; generated targets are checked against the resulting
selected payload. HEAD, full Git tree, required physical inputs, execution modes,
and clean-checkout state are checked again after execution.

`relation.json` preserves the original preparation observation that two native
HIA source files had not yet been materialized. The source gate does not build a
native package and does not reinterpret that observation as package readiness.
Later native preparation needs a separate receipt for those real inputs.

## Execution

Run at the committed producer root with Python assertions enabled:

```sh
python3 -B hia/platform/worker_ingress_current_source_r4/transform.py \
  --donor /absolute/path/to/independent-d762-donor \
  --output /absolute/path/to/fresh-evidence-directory
```

The optional `--candidate` names a clean, independent checkout of the exact
producer HEAD with all required current sources materialized. It writes exactly
seven modified originals and sixteen generated source additions, checks actual
readback and Git differences, and preserves the remaining current source and
tests. Before writing it binds the same required physical input set as the
producer; afterward it checks the retained input interval and all actual explicit
module routes in the candidate itself. This worktree is not an actual native
candidate commit. Twenty genuine
native artifacts and a separate complete qualification remain necessary.

Every subprocess retains exact arguments, working directory, timeout, input,
stdout, stderr, return code, and identities. Failures and source-interval failures
remain in their original evidence directory. A rerun requires a fresh directory.

## Acceptance boundary

The only success status is `PASS_SOURCE_RELATION_ONLY`. Native package,
whole-Worker acceptance, production activation, and Rust retirement remain
unqualified. No HIA compiler, ELF, archive, native test, functional test, or
service-budget result is synthesized by this gate.

All current decisions source and tests remain present. This composed profile does
not enable `worker_decisions_hia`; the original refusal to mix other
`TRNM_*_PROFILE` selections is preserved. A full current-profile qualification
needs its own runtime evidence. Earlier ordinary/default and decisions test
results cannot be reused as evidence for this newly composed selection.
