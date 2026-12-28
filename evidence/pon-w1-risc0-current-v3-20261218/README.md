# Actual current RISC Zero v3 build observations, 2026-12-18

This directory retains raw observations for the isolated
[W1 current-v3 candidate](../../formal/pon-nakamoto-v1/w1_current_v3/README.md).
The [migration review](../../docs/security/RISC0_MIGRATION_CURRENT_V3_20261218.md)
separates the fixed profile, actual execution, original guest lineage and
consumer acceptance. The manifest identifies every copied raw file, including
failed commands. The later [fresh proof and independent verification](fresh-proof-c1/README.md)
are retained separately from these original build observations.

## What ran

The actual build stdout reports Rust/Cargo 1.95.0. The earlier 1.100.0
attribution was a documentation error, corrected against the unchanged raw logs. In its own isolated source
and temporary directory, it ran the new profile's four tests and the original
complete relation's ten library tests. All fourteen passed without ignored or
filtered tests. Locked metadata, strict all-target Clippy, formatting and the
release build completed. The resolved graph has 309 packages and 309 nodes.
`observations-c3` retains the actual profile and native complete-relation
invocations from the new release binary. Their results are not a proof or a
whole-repository consumer qualification.

The release verifier was 45,960,512 bytes, SHA-256
`10f38435d233c1901912d31e5616427831ef2f3a3fa1697e374a1b6ccf0f04a4`.
The official unmodified r0vm was 81,308,904 bytes, SHA-256
`5cbe854677218af734a28f47df71daf43bf552c124a296300ef724ddb726fe6a`,
and its actual version command returned `risc0-r0vm 3.2.0`.
The one native relation invocation measured 853,669 ns inside the binary;
that single observation is not a throughput benchmark.

The root review independently matched the 120 selected source/input identities
before and after each reviewed build interval to the local candidate, checked
28 retained stdout/stderr streams, and inspected the complete metadata graph.
The before file wraps the roster in `files`; the after file is the roster
itself. They must be compared at that field, not by whole-JSON equality.
These observations are not immutable executable attestation.

## Preserved failures and resource choice

The first ROG build failed when a C compiler could not write its temporary
file under the host's `/tmp` quota. The second run used this task's own normal
temporary directory. An offline metadata attempt then lacked an uncached
Android dependency; a subsequent normal locked metadata request completed.
Both failed results and their logs remain here.

Before that fallback, HeptaRuntime allocated and bound a real Colab T4 for a
600-second task. All 120 selected inputs matched. Installing the isolated Rust
toolchain returned SIGXFSZ (`-25`) under the adapter's 32 MiB per-file hard
limit. No proof ran in that attempt. The provider's outer task-return status
did not override the inner failure, and its dedicated runtime was collected
and released. The unmodified 81 MiB backend itself exceeds that profile's
per-file limit. The original controller receipts remain in the audit Library
checkpoint; the raw task observations are retained under `colab-attempt`.

The separate bounded normal job has now produced a complete fresh proof. Its
receipt, independent verifier result, original failures and cost limitations
are retained in [fresh-proof-c1](fresh-proof-c1/README.md). Guest-source reproduction, actual consumers, migration approval,
post-quantum soundness, quantum work and production acceptance remain separate
obligations. No qualification flag is changed by this build evidence.
