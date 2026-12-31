# Ordinary Oracle snapshot guards

The explicit `oracle-snapshot-candidate` feature and
`TRNM_ORACLE_SNAPSHOT_PROFILE=selfhost` select the Linux x86-64
[scalar callable](../oracle_snapshot_guards_callable_v1/CONTRACT.md).
The feature and profile must be selected together. Unknown profile values
and unsupported targets fail during the ordinary Cargo build.

`OracleSnapshot::new` calls the native window and sample-count guards.
`OraclePolicy::validate_snapshot` preserves this order: policy validation;
canonical feed ID; window; canonical and ordered sources; hash; freshness;
sample count; quorum; update rate; original deviation check.

The publication reader removes only exact snapshot, policy and ID selection
blocks before checking the complete original crate identity. Existing
error variants and payloads remain intact. Quorum uses the full source-count
word. Unknown native statuses fail immediately.

## Publication and execution

The loader admits one fixed archive, one compiler and exactly 32 sorted
source inputs. These include the HIA entry, Rust callable tests, adapter,
caller, Cargo files, producer, qualification driver and migration owner.
The manifest requires UTF-8 with LF endings and canonical lowercase
archive hexadecimal. Aliased files, changed contents, altered manifest
rows and a different archive are refused.

`publish --output PATH` builds into a fresh external directory.
`--install` explicitly installs both publication files after staging and
comparing their prior bytes and file metadata. The complete installed pair
is validated. Rollback ownership includes inode, mode, size, modification
time and change time; an identical-byte rewrite or replacement is preserved.
Failures restore still-owned writes and record concurrent changes on the
original exception. `verify_existing` only validates.

Qualification first runs the retained ID and policy ordinary profiles.
It then runs original Oracle tests and snapshot adapter tests in debug
and release across all four independent ID/policy selections. Each profile
runs strict Clippy and binds the complete native code in actual executables.
Loader and profile refusal fixtures execute the Cargo boundary.

Results retain source bytes, modes, toolchain identity and complete test
executables. Callable execution, ordinary integration and whole-chain gates
are reported separately. `node_integration_complete`, `retirement_accepted`,
`whole_chain_native` and `production_activation` remain false.
