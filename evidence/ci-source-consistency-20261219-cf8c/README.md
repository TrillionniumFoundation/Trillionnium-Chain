# CI fixture and source-consistency observations

Date: 2026-12-19. Base commit: `7f8a1446177e9f39050548528f77f09feba1aec1`.
Execution host: **ai395**. This directory retains seven exact output streams, two ingress job-status records, and the source-register command capture.

The observed scope is Python workflow/receipt fixtures and a declared-source inventory. This publication adds no native Node execution, model training, network experiment, cryptographic computation or mathematical research. The source-register CLI remains **HOLD**. Overall required CI, the full corpus check and production qualification have not passed.

## Changes and identities

The candidate is the fixed base plus the reviewed patchset:

1. Replace an existing workflow environment value in the invalid-context fixture. Preserve the 490,000-byte limit, all 16 test methods and all 16 stage/context combinations.
2. Refresh the current 46-file source register for the changed Node Cargo manifest, retaining historical snapshots. Preserve 119 false and 89 null values and add an old-snapshot refusal regression.
3. Append the actual ai395 readback to the development plan and refresh only the four affected current corpus blob pins. The other 3,752 pins, historical inputs and required paths remain unchanged.

[manifest.json](manifest.json) identifies all six final candidate files by byte length, SHA-256 and Git blob, as well as the patch files used to prepare them. It does not copy those large source files into this directory.

The development-plan readback and final current-corpus bookkeeping were prepared after the recorded tests. The six final blob identities describe publication inputs; they are not an assertion that a complete six-file tree or prospective merge passed CI. The final publishing commit must be verified separately.

## Actual results and denominators

| Observation | Original | After the scoped fix |
|---|---|---|
| Ingress reader/fixture module | 16 methods; four failing context subtests; exit 1; 0.065 s | 16/16 passed; zero skips; exit 0; 0.063 s |
| Source-register module | 56 methods; four failures and one error; exit 1; 0.198 s | 57/57 passed; zero skips; exit 0; 0.195 s |
| Source-register CLI | Not represented by a new baseline CLI run here | exit 0; **HOLD**; 46 files checked; `source_revision_bound=false`; `production_activation=false` |

Original failures remain unchanged in the before logs. The ingress failure was the unrelated file-size guard preceding the intended context check. The register failure was the current Node Cargo source identity mismatch. The after results close only these scoped tooling observations.

The retained source-register command capture also records development preflight with 29 packages and `git diff --check`, both exit 0. Their success does not promote the project qualification state.

## Hosts, jobs and commands

| Capture | Host | Job |
|---|---|---|
| Ingress before | ai395 | `1a29096c460-774e-9eea` |
| Ingress after | ai395 | `1a29097272e-774e-9ef0` |
| Source-register before, patch application, after and CLI | ai395 | `1a290a4dad5-774e-9fb1` |

The two ingress status JSON files record exit 1/0, complete durable output, no truncation and no timeout. Their seven output-stream files were copied from the audit's fresh exports without adding or removing a newline.

**The historical exact ingress argv is not included in the current export.** The following is the existing repository workflow's recommended rerun command, not a reconstructed historical command:

```sh
python3 -B -m unittest discover -s scripts/ci -p test_node_authenticated_ingress_ci.py -v
```

The source-register capture retains the exact command arrays and exits, including:

```sh
python3 -B scripts/ci/test_pq_root_dependency_register.py -v
python3 -B scripts/ci/pq_root_dependency_register.py --root .
```

The before and after module invocations are separate entries around the recorded patch application. The full capture is [source_register_ai_command_records.jsonl](source_register_ai_command_records.jsonl).

Subsequent checks on a publication host are a different execution and require their own records. In particular, a direct-script invocation on another host must not replace or be conflated with the ai395 unittest-discovery observation.

## Exact-byte provenance

The ingress streams were checked against the original tool `bytes_hex`. The source-register streams were checked against UTF-8 bytes of the original JSON command-record strings. Current decoded stream sizes are:

| File | Bytes |
|---|---:|
| [ingress_full16_before.stderr.log.gz](ingress_full16_before.stderr.log.gz) | 8,028 |
| [ingress_full16_after.stderr.log](ingress_full16_after.stderr.log) | 2,809 |
| [ingress_full16_before.stdout.log](ingress_full16_before.stdout.log) | 166 |
| [ingress_full16_after.stdout.log](ingress_full16_after.stdout.log) | 305 |
| [source_register_ai_before.stderr.log](source_register_ai_before.stderr.log) | 14,823 |
| [source_register_ai_after.stderr.log](source_register_ai_after.stderr.log) | 9,636 |
| [source_register_ai_cli.json](source_register_ai_cli.json) | 8,661 |

All digests in the manifest were recalculated from the currently copied bytes. Earlier local summary files sometimes included one additional trailing newline; those earlier sizes or digests are not used as identities for these files. The original stream bytes were not normalized for publication.

The manifest also records the two status JSON files and the exact command capture. It omits its own digest to avoid self-reference. This directory is a small source-bound evidence attachment; it is not a full repository archive, complete CI validation, or authorization to activate any service.


## Publication-host verification

A separate macOS publication-host run (`1a290acf3d1-774e-a095`) passed all 16 ingress and 57 source-register checks using the existing workflow unittest-discovery entry and a canonical non-symlink temporary directory. CLI remains HOLD; development and staged preflight pass for 29 packages. Retained earlier attempts show the unsupported direct-script import path and the default macOS temporary-path alias refusal. Neither original validation contract was relaxed. The three `publication_host_*.jsonl` files preserve these observations separately from ai395. These are tooling checks, with no claim of native macOS Node or full CI qualification.

The original ingress failure stream contains unittest trailing whitespace. It is retained losslessly as `ingress_full16_before.stderr.log.gz` with deterministic gzip metadata; decompressing restores the exact original 8,028 bytes. Source whitespace checks remain unchanged.
