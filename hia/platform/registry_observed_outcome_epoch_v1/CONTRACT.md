# Observed-outcome registry source epoch

This module validates one complete source transition. It is not a native
qualification, a replacement for the retained registry reader, or a replacement
for the original Worker/ARM/Node source maps.

## Fixed relation

The retained components file is the actual public 577cb34d and 304cd39b blob
4fe454773746513a42fec7cebc1a6113b29d206e. The current file is the actual f773e779
blob 5983b03536c31dd317095c33903c2654e8c8d453. The complete files differ only by
the observed-outcome include recorded in source-epoch.json. Forward and inverse
operations validate the entire input and output, including their Git object
identities. The actual fixed commit trees, the 577-to-304-to-f773 ancestry, and
the current checkout HEAD are checked using Git with the original 30-second
read-only command budget.

The original 1229-byte subreaper source-epoch.json is a fixed data input.
Its Python modules, producer, pidfd logic, and other runtime dependencies are
not imported. The original source_history.py and source-transition-v2.json
remain byte-for-byte unchanged. Their 19 original reader bindings, original
two-path transition, complete ARM rosters, and existing guards remain theirs.

## API

Import hia.platform.registry_observed_outcome_epoch_v1.source_epoch. SOURCES
contains exactly eight paths: this module, its data, this contract, its
non-discovered controls, components.json, the original subreaper epoch JSON,
and the two frozen legacy registry files.

contract(root, head) validates real current source bytes and genuine Git
history. The supplied head must be the actual checkout HEAD. It must descend
from f773 and its components tree entry must still be the fixed current blob.
The function reads files and Git metadata; it does not write an index or source.

forward(prior_bytes, binding) and inverse(current_bytes, binding) implement
the single complete byte relation. The binding is returned by contract.
They do not qualify a native program.

execution_view_inputs(root, captured, head) takes a dictionary whose values are
(raw_bytes, {"bytes": n, "sha256": digest, "mode": mode}) tuples. Every supplied
path is verified against its actual current file and full nine-field physical
interval. All eight SOURCES must be present. The function returns a new
dictionary and a proof. The caller's dictionary is unchanged. Only components
has different bytes in the returned dictionary, and all modes remain identical.

For the persistent registry binding, pass the exact eight source inputs.
An original materialization map may also contain generated outputs; those
outputs must remain in the original producer's complete observation, rather
than being added to this source-only persistent binding.

The proof contains complete current_sources/current_source_modes and
execution_view_sources/execution_view_source_modes for its explicit
captured_paths, source_count, complete include_domains, the source epoch and
reader identities, the actual execution head/tree, and the actual read-only
Git observations. The registry domains contain all 773 current include paths
and all 772 retained include paths. Neither domain is a substitute for the
original collector's complete source closure.

## Integration

    from hia.platform.registry_observed_outcome_epoch_v1 import source_epoch as epoch

    registry_inputs = {name: captured[name] for name in epoch.SOURCES}
    execution_inputs, proof = epoch.execution_view_inputs(root, registry_inputs, head)
    retained_registry = execution_inputs[epoch.REGISTRY][0]
    stable_registry_binding = epoch.publication_binding(proof)

Retain the real current capture. Build an independent owned execution view
using its complete original roster. Use retained_registry only for the
components leaf in that view. Apply any separately reviewed three-caller
inverse with its existing helper. Do not drop source leaves, use placeholders,
or change the original source selectors or command budgets.

Import the unchanged old collector and registry reader inside the execution
view. Calling registry.binding from the current 855b module with an 817317
dictionary is insufficient: that function reads its own root and invokes the
old contract. All original guards, including the full retained 280-input guard
and its 180-second command, must still run in the view. Its old
native_compilation_uses_current_registry flag describes that retained view;
it does not establish a native qualification for the actual 855b sources.

This helper does not materialize the view or run a collector. Its proof says
execution_view_materialized=false. The producer must separately record the
actual owned view, actual original command/result, and its complete interval.
The full original current source maps, each ARM profile, nine rosters, and
generated outputs remain independently bound by the original producer.

## Publication and commit

Store publication_binding(proof) in a persistent manifest. Store the full
proof, including actual execution HEAD/tree and physical/Git observations, in
the external result.

The publication binding contains the fixed f773 epoch anchor, fixed public
predecessors, relation/reader identities, both complete explicit source maps
and modes, complete include domains, and source-only flags. It excludes the
runtime HEAD/tree, refs, inode/timestamps, and command receipts. This avoids
making the manifest depend on the commit that later contains it.

On verify_existing, run execution_view_inputs against the actual new HEAD
and unchanged real source bytes, then compare publication_binding to the
stored value. A descendant commit is accepted only after real ancestry and
the fixed current registry tree entry pass again. No old HEAD is relabeled
as the new commit.

The final M05 v3 110-source map includes qualify.py and component_partition.py.
All final static hooks must be stable before its two production manifests are
generated. Installing static candidates does not qualify their products.

## Controls

source_epoch_controls.py is deliberately not an automatically discovered
test module. It creates only independent temporary fixtures, copies actual
source bytes, and gives those fixtures read-only access to genuine existing
Git objects. It does not create historical commits, run native code, edit the
source root, or weaken original guards. Its refusals cover complete byte
endpoints, missing/stale capture, legacy sources, modes, real Git HEAD,
symlink/hardlink and same-content replacement intervals, altered domains,
and accidental qualification flags. Controls and source-only PASS reports
must not be reported as old collector or native qualification results.
