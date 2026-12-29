# Executor Profile source epoch

This namespace binds the Profile dispatch additions to genuine C1 commit
bbd2f1e239f81c5b33877b4ce293df7f6e6a2b48 and tree
7dcbaee45bb3e432ceb4c96816874d952a24fba4.

The frozen relation covers three Rust files with six literal hunks, two new
Rust files, one component include entry and 24 unchanged historical guards.
Both ends have complete source identities. A fresh process loads the unchanged
Schedule contract from the actual independent C1 worktree.

## APIs

- relations(root, baseline_root) verifies the finite actual source relation.
  Its committed_source_verified field is false.
- contract(root, head, baseline_root) also verifies every finite current input
  against the actual committed HEAD and Git tree.
- prepare_view(root, head, baseline_root) admits an existing genuine C1 worktree.
  It writes no projected files.
- verify_view(root, head, baseline_root, view) checks the same source interval again.

A publisher separately binds its complete group inputs, real production commands,
machine members, ABI and Rust consumers. Transient HEAD, roots and inode metadata
belong in external execution records. Product bindings use the frozen transition
and complete input identities. Production inputs do not depend on later V63
observations or checkout mode consumers.

## Controls

Set TRNM_HIA_PROFILE_BASELINE_ROOT to the clean, genuine C1 worktree with its
declared source modes. Before committing, run the explicit source-only classes:

    python3 -B -m unittest -v hia.tests.test_executor_profile_source_epoch.RelationDataControls hia.tests.test_executor_profile_source_epoch.ActualRelationControls

On the actual committed source, include the committed-view check:

    python3 -B -m unittest -v hia.tests.test_executor_profile_source_epoch

The two origin JSON files retain their earlier historical references unchanged.
Native execution and complete Node qualification have separate receipts.
