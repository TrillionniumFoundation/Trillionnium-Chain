# Require the complete existing RowStream gate in Snapshot qualification

The canonical Snapshot qualifier now requires three actual sequential controls:
public custody, held-WAL interleave on the same fresh Snapshot production objects,
and the unchanged complete RowStream qualification. A later failure cannot be
masked by an earlier successful control. This closes the existing-stream-full-gate
obligation while leaving five Snapshot-specific strict controls open.

## Final actual execution

The exact execution step read from the required Snapshot workflow group ran all
seven methods without failures, errors or skips in 184.051709398 seconds including
local producer preflight. The parent is 8bab26c408a5a629f6174942ff1933600fafa2de.
All 4455 global inputs and all four changed owner files were identical before and
after. The sole-plan entry and its required PQ plan pin were fixed before the run,
so the final source map is also the exact map observed during execution.

The complete positive qualifier took 67.681018519 seconds inside that run. Public
custody retains 12 controls, 132 native public calls and 21 original calls. The
held-WAL control still executes on the freshly built Snapshot shared library and
the identical three production objects. The existing RowStream gate then actually
executes all ten controls, including real kernel mremap growth and allocation
refusal, all 22 original Rust oracle cases and all three SQLite cases.
Its semantic and physical statuses are PASS; its source and image fences pass.
See [the actual control receipt](actual-controls.json).

The final shared component report has seven native builds, two direct and five
selfhost, plus eight returned calls through the shared runner. Production
build-provenance and raw-log validation pass, with all five unchanged original
Rust oracle executable fences. The immutable shared policy preparation is reused
from the preceding shard run with executable identities recorded; no new cold
preparation is claimed. [The build receipt](actual-build-validation.json) records
these finite facts separately from hosted lineage and the other 36 actual jobs.

## Exact source and provider relationship

The complete stream gate uses the same byte-identified row function sources as
the Snapshot composition and the same freshly built production provider in all
three SQLite cases. All 57 stream inputs are re-read at the outer Snapshot fence.
The four retained stream artifacts, including owner.elf and owner.image, are also
re-read and matched to their actual successful build.

The two row artifacts are distinct images:

- Snapshot rows.o: 331336 bytes,
  4a459aa5c933593a67a7a5d39b43442cb907d22804c195e092fe80843f15a80d.
- RowStream owner.image: 330753 bytes,
  7dfa7d95b8565cf41fe3ad4c5af9a84d73bcc95742c24f00d1d1a986b94ae669.

Their program headers and link layouts differ. This increment binds common
function-source bytes and separately observed artifacts; it does not claim
byte-identical ELF images. The stream owner's physical qualification remains
its own qualification. It is never transferred to the Snapshot carrier, private
arena or late-SQLite boundaries. The original standalone RowStream test and all
RowStream source files remain unchanged.

## Failure propagation and earlier observations

One negative test really executes public custody and held-WAL, then explicitly
denies the full stream qualifier entry. Its overall result is FAIL, both earlier
controls remain accurately recorded as PASS, and the full stream control is FAIL.
It takes 39.029205434 seconds and supplies no fabricated successful stream result.

The held-WAL denial test still really executes public custody first. It produces
overall FAIL, held-WAL FAIL and stream NOT_EXECUTED; it takes 28.484683194 seconds.
Both denied executions remain nested under the mandatory always-retained Snapshot
artifact root. Final helper, reference, stream input or image drift also downgrades
previous successes and prevents scoped admission.

The earlier standalone full-stream probe and initial five-method Snapshot run are
retained separately with their own base/source receipts. They are not relabeled as
the final seven-method run on 8bab26c. The [initial summary](initial-execution-summary.json)
preserves those observations; the final original commands and results are in the
raw archive.

The local original/native comparisons share the same actual userland. The
[retrospective runtime observation](runtime-observation.json) identifies the
operator-host libc at sealing and explicitly does not claim a measured libc fence
during the run or equivalence to Ubuntu hosted CI. Full hosted 37-group execution
and timing remain NOT_EXECUTED.

## Evidence and remaining Snapshot controls

The [raw evidence archive](raw-evidence.tar.xz) contains the earlier and final complete executions,
source versions, native/original artifacts, provider captures, physical traces,
denied-control observations and producer scripts. Cargo target and Python cache
intermediates are excluded explicitly. Every distinct stored payload is decoded
and hashed; every internal hardlink is checked against its earlier verified payload
and the independent original-file identity for that logical path. The full xz
integrity check passes.

The positive report is schema v3 and SCOPED_CONTROLS_PASS for exactly the three
executed controls. Strict Snapshot qualification remains FAIL for:

- native-arena-relocation
- native-allocation-failure
- late-sqlite-failure
- guarded-carrier-lifetimes
- negative-source-integrity

All Snapshot full/physical/Node/retirement flags remain false. Its top-level
physical status is SNAPSHOT_RESOURCE_CONTROLS_NOT_EXECUTED. The unchanged
20 minute job cap, all 37 mandatory partitions, original Rust tree and Cargo.lock,
537 kernels / 170 foundations / 946 HIA files, 26 retained original packages,
zero retirement and all nine OPEN whole-project gates are preserved.
