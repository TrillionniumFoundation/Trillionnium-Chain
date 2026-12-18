# Current V41 generation consumer route

This route binds current `verify`, `dispatch` and `payment` consumers to an
explicit V41 Cargo graph and inputs.v7. All V39/V40 graph authorities, input
readers, current readers, historical receipts and workflow bytes stay intact.
Source-control passes do not qualify a consumer execution or close the full
current-source CI gate.

## Complete current coverage

Every context executes the whole original-profile M12 and Node library without a
test-name filter. It reports original ignored cases separately and keeps them
unqualified. Each context uses a fresh private Cargo target and runs strict
Clippy for both consumers and all targets, without profile or compiler overrides.
The execution reader and final join both require the actual Cargo profile to
retain full debug information (`debuginfo = 2`), debug assertions and overflow
checks, with the original M12/Node optimization levels (`0`/`3`). Reduced debug
profiles remain supplemental observations and cannot satisfy this route.

| Feature selection | Direct | Selfhost | Execution group |
| --- | --- | --- | --- |
| Default | One Rust default context | Same Rust default repeated independently | Both groups |
| Verify | Required | Required | `singletons` |
| Dispatch | Required | Required | `singletons` |
| Payment | Required | Required | `singletons` |
| Verify + dispatch | Required | Required | `combinations` |
| Verify + payment | Required | Required | `combinations` |
| Dispatch + payment | Required | Required | `combinations` |
| Verify + dispatch + payment | Required | Required | `combinations` |

There are **15 unique contexts** and 16 hosted context executions, because each
group executes default independently. The final join requires the repeated
defaults to match in complete named registry, ignored names and reasons, original
profile, and execution result. Each combined registry must equal the union of
its selected singleton registries. Both backends must agree for every selection.

A sufficiently provisioned host can execute the unsplit route:

```sh
python3 -B scripts/ci/run_generation_current_consumers_v41.py \
  --inputs /absolute/fresh/inputs/inputs.json \
  --expected-head <full-triggering-commit> \
  --output /tmp/g41/current --group all
```

`hia_exact_ci_inputs_v41.py prepare` must prepare inputs from that same committed,
clean producer and the genuine pinned Hepta source. Both hosted groups prepare
independently in the same workflow attempt, including the real fixed-point
compiler and original locked crates. No old receipt is reassigned to new source.

## Execution and evidence checks

Each group freshly executes standalone dispatch and payment qualification on
both backends. Selected Cargo coordinator archives must match those fresh
component bytes. Verify retains its unchanged V39 source/Core, raw-object and
normalization replay authority. Every selected coordinator is checked against
each actual executed M12 and Node ELF, including complete text and call targets.
Common prepare/local-mutation/fold outputs remain retained; this route does not
claim independent requalification of every retained historical native object.

Source snapshots bind active tracked bytes and modes to the triggering Git tree.
Actual compiler dep-info must stay inside the captured source and original Rust
`include_*` fixture domains. All 162 original locked crate archives and their
actual unpacked sources are checked; the active registry domain remains 157
packages. Source, registry, compiled fixtures and Python identities are rechecked
across every context and at completion.

Before a context starts, an actual bind/connect/accept Unix-socket round trip
checks its temporary directory. The longest original socket sidecar must fit the
Linux 107-byte pathname budget. Hosted outputs use the short
`/tmp/gc41-<run>-<attempt>-<group>` root. Socket refusals remain failures.

Completed contexts retain actual test ELFs, all native outputs and archives,
compiler dep-info and build logs before deleting only their private rebuildable
Cargo target. Failed contexts retain their targets and raw logs. The workflow
archives successes and failures without suppressing the original exit code.

A group reports only `CURRENT_V41_REQUESTED_CONTEXT_GROUP_PASS`, with both global
qualification flags false. The final streaming join checks archive checksums,
canonical unique ordinary members and complete inventories. It extracts and
executes no archived path. It requires the same head and workflow attempt,
compares complete source/Git bindings, original registry contents, compiler
identities and compiled fixture domains, and replays every named test result
from the full raw libtest streams. Original profiles, strict Clippy commands and
actual invoked executable identities are checked as well.
The join independently parses every retained rustc dep-info file, including
escaped paths and line continuations. Per-file declarations and the complete
checkout/fixture dependency union must match those actual bytes exactly; an
empty or truncated source map and omitted dep-info files are refused.
An unchanged retained V41 M12 dep-info fixture anchors the parser to its 25
actual source paths. It is a parser observation, with native qualification false.

The join reads each selected archive member and replays its machine text and
call targets against every retained executed library ELF. It holds only one ELF
at a time and keeps the original archives. All 15 contexts, both backends and
exact singleton unions must pass before the current full-library and composition
flags become true. A partial or failed producer group cannot be promoted.
Historical original Rust/PQ qualification, original verify59/payment40 comparison,
ignored funded tests, whole-chain native execution and production activation
remain separate and explicitly false.

## Original parser observations

The V41 fixture retains a40 Node execution bytes, complete/ignored registries,
command, independent observation and original reader error. That actual original
library observed 1,534 passes, 43 original ignores, zero failures and zero filters
across 1,577 registered tests. Its frozen a40 reader still failed. The retained
V40 interleaved parser accounts for every named outer test and nested child frame;
it does not infer success from counts. These controls do not constitute a new
V41 Node execution or replace a historical receipt.

## Historical automatic-trigger blocker

These unchanged workflows still trigger on current Cargo/HIA changes and
correctly refuse the incompatible newer graph:

- `.github/workflows/generation-verify-consumer-v39.yml`
- `.github/workflows/generation-dispatch-consumer-v40.yml`
- `.github/workflows/generation-current-consumers-v40.yml`

Their frozen authority does **not** make those current automatic triggers
operationally correct. This patch adds
`.github/workflows/generation-current-consumers-v41.yml` as the current 15-context
entrance. It does not claim that old workflows pass the payment tree or that the
repository's whole CI is green.

A separate reviewed routing change remains necessary: preserve old workflow bytes
as historical artifacts, bind historical execution to explicit genuine historical
refs, and route current source through separately versioned complete coverage.
Relevant byte guards include `test_hia_generation_current_consumers_v40.py` and
the additive V41 controls. Preserve all historical failure receipts and open
qualification obligations. Relabelling old graphs, projecting newer metadata into
them, silently skipping required gates or redefining historical digests cannot
satisfy this routing obligation.
