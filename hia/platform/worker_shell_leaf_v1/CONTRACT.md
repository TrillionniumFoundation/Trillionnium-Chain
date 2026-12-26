# Worker shell leaf and full-path ownership

The existing `TRNM_WORKER_SHELL_PROFILE=selfhost` route keeps its original
`shell_program_classification.hepta` full-path implementation, boundary API and
`trnm_worker_shell_program_hia_v1` symbol.

The decisions route uses `shell_program.hepta` after the original Rust
`Path::file_name().and_then(...).unwrap_or(program)` observation. Its separate
`shell_program_leaf` boundary and `trnm_worker_shell_leaf_hia_v1` symbol preserve
that leaf-only contract. For example, the leaf entry returns false for the
literal `/bin/bash`; the original full-path entry returns true. The ordinary
decisions caller first observes `bash`, for which the leaf entry returns true.

Both profiles can be selected in one Cargo build. The existing explicit
full-path selection retains precedence in `parse_command_spec`; the decisions
helper uses the leaf owner when the full-path profile is absent. Neither source
is substituted under the other's symbol. The default original Rust route,
quote and empty-command errors, error mapping, program and argument copies keep
their original order.

`static_build.py` emits the import-free leaf object using the exact locked
Selfhost compiler and publishes a distinct one-member static archive. Symbol
renaming must leave every instruction byte unchanged. Its source binding
includes the complete caller, both boundaries, both HIA implementations, the
Cargo selectors and the functional tests. The complete selected helper and
original Rust helper must match their retained standalone comparison fixture.
The Cargo build verifies exact current source, manifest and archive bytes before
linking and rechecks sources after staging. Merely enabling a Cargo feature does
not select a native profile.

The native functional suite exercises all eleven names and all 1,140 ASCII case
variants, 11,264 single-byte substitutions, path/Unicode/long-input behavior,
2,048 deterministic UTF-8 paths and unchanged mutable spans. The separate
response-control suite checks full-width u32 and mutable-guard refusals. The
coexistence regression links both actual HIA objects in one ELF and verifies
that their distinct contracts and the original caller's Path observation agree.
These component observations do not claim complete Worker or Node qualification.
