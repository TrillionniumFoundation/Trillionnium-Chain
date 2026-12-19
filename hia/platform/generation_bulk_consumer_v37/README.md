# Checked-fold generation consumer profile V37

This explicit profile connects the existing V34 checked-copy fold to the
ordinary M12 prepare and local-mutation carriers. It reuses the V32 prepare
program and the V33 bind, fail and cancel program. The original journal format,
record domain, owner interface, SQLite connection and error types are retained.

## Selection

| Selected M12/Node feature | Prepare | Bind, fail and cancel | Actual native fold |
| --- | --- | --- | --- |
| Default | Original Rust | Original Rust | No native carrier selected |
| `hia-generation-prepare-native` | V32 HIA | Original Rust | `trnm_g32_fold_step` |
| `hia-generation-local-mutation-native` | Original Rust | V33 HIA | `trnm_g32_fold_step` |
| Both original native features | V32 HIA | V33 HIA | `trnm_g32_fold_step` |
| `hia-generation-checked-bulk-fold-native` | V32 HIA | V33 HIA | `trnm_g34_fold_step` |

The new M12 feature explicitly includes both original native consumers and
the boundary's `checked-bulk-fold` feature. Node forwards that single combined
profile. Cargo unifies features for a package, so selecting the new profile
selects the checked fold for every invocation through these two carriers in
that executable. Existing selections retain their original behavior when the
new feature is absent.

The carriers select an actual native function pointer. The four initial/next
bank calls use that selection; there is no exported-symbol alias and no
fallback from a refused checked-fold build to the original archive.

## Native archive contract

The new producer creates `libtrnm_generation_bulk_prepare_v37.a` containing
exactly `g34-fold.o` and `g32-prepare.o`. Their public entries are
`trnm_g34_fold_step` and `trnm_g32_prepare_step`. V33 mutation continues to use
its separate original archive. The original V32 two-member archive is not
linked by the new profile because it includes the original fold object.

The build writes a new `OUT_DIR/v37-bulk-prepare` directory and retains compiler
stdout and stderr. Direct and Selfhost remain explicit backend selections.
Selfhost retains the original compiler path and SHA-256 contract; Direct is
not changed by a compiler environment variable.

The producer, independent readback and final consumer qualification have
separate responsibilities. Required observations include the complete
selected source and Core, actual raw and normalized objects, archive member
names/order/bytes, both public entries, full linked text and relocations, and
the executed M12/Node binaries. An altered body with an updated receipt hash
must still fail reconstruction from the admitted source. The new consumer
image must contain the selected V34 fold and exclude the old V32 fold entry.

## Cargo admission and validation

The versioned V37 graph admits only three reviewed feature declarations on
the complete V33 manifest roster. Workspace membership remains 29 and the
main lock retains its 162 registry packages. Original features, dependency
versions, package metadata and defaults stay fixed. Default Cargo metadata
must retain all packages, targets, dependency edges and resolved features;
duplicate package or resolve-node identities are rejected before indexing.

The document controls can run with an explicitly retained document fixture
while a canonical Git checkout is unavailable. That mode reports its scope
and cannot establish actual Cargo metadata, a committed source, native
execution or public qualification. Publication requires genuine baseline Git
objects, complete actual Cargo metadata, formatting and strict Clippy, source
interval checks, and the retained M12/Node tests on each native backend.

This candidate has not completed the actual Rust consumer gates. The original four
funded heavy tests retain their bodies, reasons and original deadlines. Full
Rust retirement, default activation and whole-chain production acceptance
remain separate unfinished requirements.

## Exact consumer CI

The dedicated [runner](../../../scripts/ci/run_generation_checked_bulk_consumer_v37.py)
and [workflow](../../../.github/workflows/generation-checked-bulk-consumer-v37.yml)
require `inputs.v4` paired with the V37 graph. They create fresh Cargo targets
for the genuine a78 default, the current default, Direct checked fold and
Selfhost checked fold. Each native consumer must expose exactly the prepare,
local-mutation and checked-fold feature closure. The original PQ provider
configuration, M12 and Node test profiles, required test names and four ignored
funded tests remain unchanged.

The runner reads the archive emitted by each actual Cargo invocation. Independent
source/Core reconstruction, normalization and exact member checks precede the
readback of the executed M12 and Node ELF files. The complete text and call
relocations of the checked fold, prepare and mutation objects must be present.
The original local-mutation archive keeps its original V32 fold-interface
receipt; that receipt is not rewritten to claim that it emitted the V34 fold.
The V37 composition is bound separately to the actual checked-fold archive.

The complete 58-case original Rust method observer is executed in a separate
new target. Its output is compared with the actual checked-fold and mutation
objects, including exact results, complete physical journal state and recovery
checkpoints. The 31 complete-state checks use inspected images linked from the
actual two-member Cargo archive. These supplemental observers do not replace
the actual Node and M12 suites.

The new readback scope binds all six native selector environment variables to
the admitted Cargo invocation, removes absent values and restores the previous
scope even on failure. The original three pinned HIA tool checks remain in
force. A producer, registry, compiler, provider, Python or compiled-input interval
failure prevents a final PASS.

[Consumer controls](../../../scripts/ci/test_hia_generation_checked_bulk_consumer_v37.py)
reject missing or extra generation features, incomplete boundary selection and
selector leakage. The [graph controls](../../../scripts/ci/test_hia_exact_ci_graph_v37.py)
also execute the current-input domain controls. Their fixture mode clearly
reports that no Cargo metadata or native consumer has executed.

## Producer API

[`build_static.py`](build_static.py) takes `--repository-root`, `--output`, and
`--backend direct|selfhost`. The CLI creates an absent output directory and
requires it to be empty. A programmatic caller creates its empty output first
and calls `build(root, output, backend, compiler=None, compiler_sha256=None)`.

Selfhost accepts the existing `TRNM_HIA_PREPARE_COMPILER` and
`TRNM_HIA_PREPARE_COMPILER_SHA256` pair or the corresponding explicit CLI flags.
The compiler must be the admitted 673,903-byte E3 ELF with SHA-256
`87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54`.
The source and native tools use the existing pinned F33 toolchain. No fallback
compiler is selected.

Each source is independently composed and Core-checked. Both composition and
Core identities are fixed to the published V34 fold and original V32 prepare.
The complete source union, raw native objects, emitted Core JSON, normalization
commands, native tool identities, selected environment and deterministic archive
are retained in `v37-native-build.json` and its adjacent files. The archive
parser checks every member, order, byte extent and symbol-index destination.
The receipt closes source, tool, compiler and selector-environment intervals.

Emission alone reports `NATIVE_STATIC_ARCHIVE_EMITTED_NOT_EXECUTED`.

## Independent archive and executable readers

[`readback.py`](readback.py) exposes:

```python
archive(root, actual_directory, fresh_evidence_directory, backend,
        compiler=None, compiler_sha256=None)

linked_image(root, actual_elf_bytes, actual_directory,
             permitted_native={"trnm_g34_fold_step", "trnm_g32_prepare_step",
                               "trnm_g33_mutate_step"})
```

`archive` freshly emits the two native objects from the actual source/Core,
compares the complete original compiler receipts and raw bytes, independently
replays symbol normalization, and reads both actual archive members. It returns
the per-role source, Core and raw/normalized/replayed identities, the exact
archive roster, and data-only rejection controls. This native replay does not
build any Rust crate.

`linked_image` accepts the bytes of an executable whose identity the caller
binds to its actual test execution. It checks the complete machine text and every
link-time call relocation of both V37 objects against that ELF. The public
native entry set must be exactly the two V37 entries, or those entries plus
`trnm_g33_mutate_step`. The V33 mutation reader separately checks that third
object. The original `trnm_g32_fold_step` must be absent. The helper does not
compile Rust or execute an ELF.

Controls reject an omitted source, altered raw code with a rewritten receipt,
changed Core identity, altered normalized code with a rewritten hash, archive
member modification, extra or truncated members, and altered linked text,
entry addresses or call destinations. Modified objects and images are never
executed.

## Static pair qualification

[`qualify_static.py`](qualify_static.py) takes `--output`, `--backend`, optional
compiler selectors, and optional `--candidate-directory`. Without a candidate
directory it creates the fresh V37 archive itself. With one it admits and tests
the actual existing Cargo archive without modifying it. Both modes build a
fresh original V32 fold/prepare reference pair.

Each pair is linked into two inspected compatibility images. Both actual
archive members are retained in each image. The original complete fold cases
cover 0, 1, 180, 181, 512 and 4096 records; every byte of the complete fold coordinate and record banks
must match. Both actual prepare/fold pairs run the original 31 complete-state
rejection controls, equivalent record permutation and legal later suffix.

The actual SQLite carrier also executes fresh prepare and closed/expired replay
at 0, 181 and 4095 historical records. It compares every coordinate and bank
byte, output and callback observation, transaction order, complete journal and
configuration, and physical database image. The retained databases and reports
remain in the qualification directory. A genuine forbidden three-member
archive is constructed and rejected before linking.

Success reports `PASS_NATIVE_STATIC_PAIR_DIFFERENTIAL`. It qualifies this
static pair against the retained HIA reference domain. It does not claim Rust
or Node execution, a service speedup, complete chain replacement, funded proof
execution, or production activation. Cargo consumer and public CI qualification
remain distinct gates.
