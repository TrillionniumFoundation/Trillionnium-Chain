# Merged Worker/Profile source epoch

This namespace binds the reviewed Worker caller union to an actual committed
merge. The original Executor/Profile and Worker/Profile histories remain
immutable.

## Source roots

Every public publisher API takes five source arguments in this order:
`root, head, baseline_root, source_parent_root, incoming_root`.
The roots must be genuine, independent worktrees. The baseline is the fixed
C1 commit. The historical source-parent anchor is
`b2db49104fc746e3af1fffae045edd2bee45eb9d`; the incoming anchor is
`ef8b3d4c758e222b0cc156601f94078e5a90ef65`.
The actual merged HEAD must descend from both anchors and C1. Anchors identify
preserved source history; they do not replace the actual merge parents.

The unchanged Worker/Profile reader executes in a separate Python process
from the genuine source-parent checkout, with its actual module filename.
The unchanged Executor/Profile contract executes against the current source
and genuine C1. The incoming checkout supplies its exact committed caller
bytes. Its generation readers require their separate historical checks.

The relation binds all 26 reviewed callers, seven finite metadata inputs,
18 preserved source readers, the complete preceding source scope, and this
namespace. The registry successor preserves both historical registry helpers.
Seven retained caller files change; other retained caller bytes stay fixed.
Every bound current source must equal its actual HEAD blob. Physical modes
retain the genuine C1 exceptions, including the three inherited 0600
publisher sources. Historical checkout HEADs, trees, source intervals and
clean status are checked before and after admission.

## Production and qualification

The Worker, ARM and Node entry points take explicit
`--source-parent-root` and `--incoming-root` arguments alongside the original
CLI inputs. Output directories must be outside all four source roots.

Actual native emission still runs the original C1 programs with their original
commands, budgets, complete archive rosters and readback checks. New current
envelopes bind this committed merged source relation. Worker publishes 56
files for 18 native carriers, ARM publishes 30 files for nine carriers, and
Node publishes 18 files for six archives and 49 members. Original archive
bytes, typed interfaces and transactional installation remain unchanged.

Source admission alone does not qualify native production or ordinary
execution. Current native receipts must be freshly produced and read back.
The ordinary combined Worker and full Node qualifiers, service budget and
cross-target checks remain separate required work. All whole-chain and
production-activation flags remain false.
