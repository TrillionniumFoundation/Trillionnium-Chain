# Worker shell program classifier

Status: isolated source candidate. No Worker, Node, Cargo, or production
qualification is implied. This candidate is not part of the current 125-source
Node/Worker convergence overlay.

## Current source and ownership

The fixed source baseline is commit
8089632b9307882fdade69e20d951bcdcf6d3d15. The live caller is
trillionnium/crates/trnm-worker-agent/src/main.rs. The existing
command_runtime_parse.rs and llm_runtime_exec.rs copies are not reached by the
ordinary Cargo module graph and remain unchanged.

The selected caller retains exactly:
Path::new(program).file_name().and_then(|v| v.to_str()).unwrap_or(program).
It passes that borrowed UTF-8 leaf to the typed boundary. HIA performs ASCII
case folding and complete-name membership for precisely:
sh, bash, zsh, dash, ksh, csh, tcsh, fish, cmd, powershell, pwsh.

No filesystem call, canonicalization, PATH lookup, symlink resolution, Unicode
normalization, executable-extension stripping or process execution is added.
The original shlex call, quote error, empty-token error, original program clone,
shell error, argument clone and return remain in their original order. Both
ordinary caller bodies and their error mappings remain byte-for-byte unchanged.

The default route calls the complete original helper. The original helper is
also retained under test. Selection still requires the existing explicit
worker-decisions-candidate feature and TRNM_WORKER_DECISIONS_PROFILE=selfhost.
The existing feature, host/target, dependency metadata and profile gates are
not weakened. Merely enabling a Cargo feature does not select HIA.

## Exact native interface

The HIA source is self-contained. Its first function is exactly
f0(readbuf, mutbuf, mutbuf) -> u32, compiled with the pinned Selfhost byte-buffer
profile and renamed to trnm_worker_shell_leaf_hia_v1. The integrated boundary is
`shell_program_leaf`; the independent complete-path profile retains
`shell_program` and `trnm_worker_shell_program_hia_v1`. The distinct symbols
allow both original contracts to coexist in one Cargo build. See
[the current leaf archive contract](../../platform/worker_shell_leaf_v1/CONTRACT.md).

The native ABI is six C arguments: input pointer and usize extent, output
pointer and usize extent, scratch pointer and usize extent. The input is the
complete observed leaf. Return 1 means forbidden and return 0 means permitted.
Every byte string has a result. The raw ABI does not require UTF-8 validation;
the safe Rust API supplies a UTF-8 str. No return value is narrowed to u8.

All three spans remain unchanged. Output and scratch are unused, have no minimum
capacity, and may be empty. The function allocates nothing and retains no
pointer. Valid live spans and disjoint mutable spans are caller preconditions,
including when the input is read-only; no general arbitrary-pointer or alias
validator is claimed. The typed boundary supplies disjoint stack arrays and
rejects either mutable guard change or any full u32 result outside 0 and 1.

HIA first tests the complete input extent. Only lengths 2, 3, 4 and 10 can match.
Every loaded position is a fixed offset below its preceding exact length gate.
ASCII folding changes only bytes A through Z; every other byte is unchanged.
Each matching branch compares every byte. There is no policy size ceiling and
no integer truncation of the input length. Lengths outside that set return 0
without loading input bytes. Output and scratch are never written, including
for zero capacities.

## Source and publication preservation

source_inverse.json binds the complete parent and candidate bytes for main.rs,
the boundary lib.rs and the Worker decisions producer. Its explicit regions
must recover each complete parent; preserving only selected snippets is not
sufficient. The original tests.rs is pinned as an unchanged input.

The producer starts from the actual 30-entry static_build.py (26535 bytes,
SHA256 b7c84f4d6a0df74f40583324eea5cbeb3850de9c3b7ec5ea6d28f6676902607d).
Only the shell entry and its explicit source/test dependencies are added. All
30 predecessor entry tuples, ordering, build logic, original full-text checks
and retained test-only policy rule remain unchanged. The prospective symbol
roster is 30 ordinary entries and 31 unit-test entries. No predecessor archive
or publication is rebuilt, replaced or qualified by source preparation.

A later complete publication must bind the then-current source bytes and
preserve all predecessor objects. This standalone record is not a source-bound
31-member archive, a real Cargo ELF, or a Worker acceptance report.

## Fixed finite functional validation

The planned real-native harness uses the new HIA object and the exact selected
main helper text. The complete pinned original helper is the primary oracle.
Exactly five test IDs are admitted:
- original_names_all_ascii_case_variants
- exact_boundaries_and_path_observation
- unicode_and_long_original_programs
- seeded_utf8_program_differential
- raw_full_byte_domain_and_untouched_spans

The first covers all 1140 ASCII case combinations across the eleven names.
The seeded differential has exactly 2048 UTF-8 program inputs. The raw-byte
case covers all 11264 single-byte substitutions across those names and all
specified zero/small output/scratch extents with surrounding sentinels.
The raw oracle list is extracted from the pinned original helper and is
explicitly distinct from the complete Path-behavior oracle.

A separate mock-only harness admits exactly
typed_u32_and_mutable_guard_refusals. It checks valid returns, eight invalid
full-width u32 values including 256/257/65536, and both ends of both mutable
guards. It confirms one native call per request and borrowed pointer/extent
transport. It does not link HIA and is not native equivalence evidence.

The three existing parse_command_spec tests remain in the live tests.rs source.
They are bound and kept byte-for-byte; the standalone classifier validation
does not execute them or claim to execute the normal Worker test binary.
No Cargo, Worker, Node, broader tests or research target is admitted.
