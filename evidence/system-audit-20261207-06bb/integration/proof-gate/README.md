# W1 upstream-security reader: exact historical evidence reproduction

## Outcome and scope

The sparse-checkout reproduction blocker is closed. The unmodified main checker can read its exact historical inputs, all 14 original test methods pass, and `--require-current` still correctly refuses current use. This is a source-bound diagnostic replay, **not a new W1 proof, verifier execution, exploit reproduction, dependency migration, or production qualification**.

The source is Trillionnium-Chain main commit `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`, isolated on branch `test/chain-proof-gate-20261207-06bb`. No checker, test fixture, manifest, permission, qualification flag, or retained historical byte was edited. The worktree was clean after hydration and execution. [RESULT.json](RESULT.json) records command exits, hashes, source identities and scope flags.

## Before and after

| Original command | Sparse checkout | Exact evidence materialized |
| --- | --- | --- |
| `python -B scripts/ci/test_w1_upstream_security.py` | Exit 1; 13 PASS, 1 ERROR; missing retained `succinct.bin` | Exit 0; 14 PASS, 0 ERROR |
| `python -B scripts/ci/w1_upstream_security.py` | Not run at this stage | Exit 0; `KNOWN_AFFECTED_SELECTED_PROFILE` diagnostic |
| `python -B scripts/ci/w1_upstream_security.py --require-current` | Exit 2; missing retained `succinct.bin` | Exit 2; `selected proof profile is not eligible for current use` |

The initial failures remain in [initial-tests.stderr](initial-tests.stderr) and [initial-require-current.stderr](initial-require-current.stderr), with separate command receipts. The complete results remain in [complete-tests.stderr](complete-tests.stderr), [complete-diagnostic.stdout](complete-diagnostic.stdout), [complete-require-current.stdout](complete-require-current.stdout), and [complete-require-current.stderr](complete-require-current.stderr). A wrapper used to capture a failing command can exit zero; the receipts preserve the actual child exit codes shown above.

The two final CLI stdout files are byte-identical, SHA-256 `ee34488048e35a2797411174cdfe4b74ec7ce8c2e09a7ea5e671cb2795f7ba29`. The current-use invocation additionally emits the refusal to stderr and exits 2. Therefore diagnostic exit zero is not current-use approval.

## Exact dependency closure

The original mapping contains 16 project files, six retained proof-related files and one compressed upstream snapshot: 23 pinned files totalling 1,268,614 bytes. The largest file is 375,928 bytes. Adding the register and mapping yields the reader's 25 observed files. The seven missing evidence files total 950,176 bytes; no large archive or substitute receipt was necessary.

| Repository path | Bytes | Git blob at the fixed commit |
| --- | ---: | --- |
| `evidence/pon-w1-full-v2-20261105/succinct.bin` | 257,014 | `b406d90892c277fede192978af9811f4d12e62d0` |
| `evidence/pon-w1-full-v2-20261105/header.bin` | 318 | `7e84b7b2e9c47b23569d6c98916e25a172b3e7ec` |
| `evidence/pon-w1-full-v2-20261105/expected-artifacts.bin` | 64 | `8a1e552cc362202bb9829e49912f241497bfd4f8` |
| `evidence/pon-w1-full-v2-20261105/input.bin` | 49,506 | `d4a4d2f9af938e85df5f3b85a8ad8764b1f7420a` |
| `evidence/pon-w1-full-v2-20261105/guest.bin` | 375,928 | `7452c0d2f180eb2a88719aaf09da74f1e03b52a8` |
| `evidence/pon-w1-full-v2-20261105/proof-result.json` | 198,014 | `882a48d27c8ad7848c7a9e7eb6b2efcc6459e76a` |
| `evidence/pon-w1-qrom-implementation-20261107/upstream-sources.json.gz` | 69,332 | `bf398d326cce1069beaa1b053ca39ef3e157e386` |

[REQUIRED_GIT_BLOBS.json](REQUIRED_GIT_BLOBS.json) records all 23 paths, Git identities, byte counts and SHA-256 pins. [HYDRATION_VERIFICATION.json](HYDRATION_VERIFICATION.json) records materialization and checks against those original identities. The final receipt separately verifies the checker, original tests, two imported readers, register and mapping against their original Git bytes. All 25 reader observations were checked against the files actually read, and the 23 mapping inputs were rechecked after execution.

An ordinary shared clone initially failed while traversing a missing partial-clone object; its output remains in [setup-shared-clone-failure.log](setup-shared-clone-failure.log). This does not establish repository corruption. The successful isolated sparse checkout used the fixed source commit and read-only existing Git objects. The first hydration command supplied an unsupported `--no-cone` option to `sparse-checkout add`; [hydrate.stderr](hydrate.stderr) preserves exit 129. Repeating `git sparse-checkout add --stdin` in the already configured non-cone checkout materialized the exact seven files successfully. These setup failures were not hidden or counted as passing tests.

## What the successful run establishes

The reader reports the selected historical profile `trnm-w1-risc0-3.0.6-poseidon2-join-v2` and 15 affected locked package instances across three backends. Those are five package names in each of three lock contexts, **not 15 distinct vulnerable crates or 15 vulnerabilities**. The exact SDK declarations are `=3.0.6` for both verifiers and `=3.0.3` for guest-v2.

The frozen policy observes upstream state dated 2026-11-11. This replay is not a live advisory lookup or a new claim about the latest upstream release. It binds selected declarations and retained artifact bytes; it does not prove which crate bytes a native process loaded. One original test reads the real selected source; the other 13 provide synthetic temporary negative/control cases. They do not execute 14 real proofs.

The four blockers remain:

- `UPSTREAM_AFFECTED_LOCKED_PACKAGES`
- `NO_REVIEWED_MIGRATED_PROFILE`
- `REGENERATED_PROOF_AND_VERIFIER_BINDING_REQUIRED`
- `HISTORICAL_IDENTITY_REQUIRES_MIGRATION_REVIEW`

`current_proof_use_eligible`, `migration_approved`, `fresh_verification_performed`, `actual_w1_exploit_reproduced`, `whole_chain_pq_qualified`, and `production_activation` remain false. Quantum security bits and the actual lifetime failure bound remain null. The unchanged `require_current` policy has no approved migration route and rejects even a caller-mutated approval boolean. This preserves the distinction between historical interpretability and present authority.

## Primary source and reproducibility

The unmodified [checker](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/scripts/ci/w1_upstream_security.py), [14 original tests](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/scripts/ci/test_w1_upstream_security.py), [register](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/config/pon/w1-upstream-security-v1.json), and [mapping](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/config/pon/w1-qrom-implementation-current-v2.json) define this experiment. `inspect` binds the selected sources and artifacts, while `require_current` at line 291 and CLI handling at line 299 separate a diagnostic from approval.

From a checkout of that commit with the listed files available:

```sh
bash scripts/project-preflight.sh
python -B scripts/ci/test_w1_upstream_security.py
python -B scripts/ci/w1_upstream_security.py
python -B scripts/ci/w1_upstream_security.py --require-current
```

The final command is expected to exit 2. No prover should be launched to reproduce this reader result.
