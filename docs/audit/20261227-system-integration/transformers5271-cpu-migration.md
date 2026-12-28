# Transformers 5.27.1: selected CPU pilot migration

This increment migrates the canonical CPU requirements and the selected ordinary
`llm_runtime_pilot.py` CPU entry. It retires current writes through the old hosted
intent namespace. It is a candidate with bounded functional observations, not a
complete Hepta release, pretrained campaign, model qualification or production
activation.

The source baseline is
[`8db3d916fd749d308294e8f11092f86ab76abb1d`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/8db3d916fd749d308294e8f11092f86ab76abb1d).
The machine-readable [observation](transformers5271-cpu-observation.json) records
successful groups, failed observations, source hashes and remaining scope.
[Profile metadata](../../../config/pon/model-runtime-transformers5271-cpu-v4.json)
is descriptive; the executable admission checks remain in the loader and pilot.

## What changed

| Surface | Current behavior | Evidence boundary |
| --- | --- | --- |
| Canonical CPU installation | `scripts/ci/model-runtime-cpu-requirements.txt` now equals the complete new 5.27.1 lock | Complete download, offline dependency resolution/install, `pip check`, actual imports and wheel-hash inventory on Linux x86_64 |
| Explicit profile lock | `scripts/ci/model-runtime-5271-cpu-requirements.txt` | Both lock files have SHA-256 `3e7f59a92640308182beca806b0ae5ee7bc6c6bc9dd0fbe33bd1e7a40d9e3453` |
| Ordinary CPU pilot | New `trnm-transformers5271-cpu312-base-material-v4` profile, required in the plan and loaded-object binding | Real local tiny model capture, loading, forward computation, readback and journal reservation |
| Old hosted writes | CLI `register`, `validate` and `execute` refuse; direct `register()` and `execute()` also refuse before effects | Actual CLI and direct API negative controls |
| Historical hosted reader | Accepts the reviewed fixed-8db core-source/lock byte family and old strict intent format | Actual synthetic Git/SQLite controls, including rejection before repository-module imports |
| Cell/Hepta release | Not migrated or qualified by this increment | Existing explicit export lists and inherited/neural worker entries remain separate open work |

The installed closure contains 46 locked distributions, plus the separately
recorded bootstrap `pip==26.3`. Actual key versions include Torch `2.9.1+cpu`,
Transformers `5.27.1`, PEFT `0.22.0`, tokenizers `0.23.3`, safetensors `0.8.0`,
Hugging Face Hub `2.6.0`, kernels `0.19.1` and filelock `4.4.2`. The native
environment was CPython 3.12.16, x86_64, glibc 2.43. No native aarch64 execution or
complete aarch64 closure qualification is claimed.

The canonical lock was downloaded with its original hashes. For the subsequent
fully offline install, the two architecture-specific Torch URL requirements
were projected to the exact local wheel version while preserving their original
architecture markers and wheel hashes. All 46 install-report wheel digests were
checked against the original lock. This does not mean that changing a single
version string would have completed the migration.

## Loaded bytes and ordinary entry

The new loader reuses the existing immutable byte capture. It checks both lock
digests, the selected CPython/CPU package profile, safetensors inventory, actual
model structure, tied parameters, tokenizer state and loaded-object identity.
The explicit tokenizer construction preserves the source BPE/Digits/ByteLevel
semantics; the unadapted automatic GPT2 conversion remains a separately observed
semantic mismatch. Tests retain that negative observation.

The ordinary CLI establishes `USE_HUB_KERNELS=0`, `HF_HUB_OFFLINE=1` and
`TRANSFORMERS_OFFLINE=1` before optional package imports. A direct Python caller
must satisfy the same policy. A late attempt to change policy after optional
libraries were imported under inconsistent settings is refused.

`load_model()` first checks the selected plan/profile, then captures and verifies
the material bytes and snapshot identity. Optional environment/package admission
follows those checks. This preserves the original standard-library refusal
contract: a changed tokenizer, config or weights file is rejected as a material
mismatch even when optional model packages are absent. The tokenizer and model
helpers retain their own runtime checks.

The profile is carried through public plans, registered plans, child receipts,
contract construction and the trial journal. The actual tiny Llama fixture
reaches capture, load, forward execution, readback and reservation through the
ordinary loader. The full target-model contract deliberately rejects that tiny
family. No downloaded pretrained weights, full target-model positive contract,
model benefit, independent custody or FinalUse claim follows from these tests.

## New records and preserved history

| Record | New namespace |
| --- | --- |
| Public pilot plan | `llm-runtime-transformers5271-cpu-pilot-plan-v1` through `-v4`, paired with the existing four exit-observation profiles |
| Registered plan | `llm-runtime-registered-public-pilot-plan-v2` |
| Reservation event | `reserve-v3` / `llm-runtime-trial-reservation-v3` |
| Stored replay interpretation | `llm-runtime-public-history-transformers5271-v3` |
| Actual child receipt | `llm-runtime-actual-child-v2` |
| Assessment | `llm-runtime-actual-pilot-assessment-v4` |

The new versions bind the explicit model-runtime profile and source identity.
Old unversioned and `reserve-v2` journal records keep their frozen interpretation;
the reader does not import the current pilot to reinterpret them. The checked-in
`llm_runtime_8db_reservation_v2.json` is a synthetic reservation produced by actual
baseline 8db code, not a production ledger. Tests read its original rows without
rewriting them and retain the spent allowance. The migration does not reset an
existing policy, refund an attempt or retry an old campaign.

Hosted compatibility has a narrower source boundary than the journal reader.
The current `validate()` function is only a reader for the **fixed-8db
core-source/lock byte family and the old strict intent format**. Seven reviewed
core digests are checked before importing repository runtime/ledger modules.
An otherwise self-consistent current source and plan cannot acquire historical
admission by retaining the old outer intent schema. This is not a promise that
every historical source version remains accepted.

Historical hosted tests read exact baseline files through `git show` into
disposable synthetic repositories. Their old writer/execution simulations are
loaded only from those fixture bytes; mocked command/download boundaries apply
to that historical module. Current production-facing write APIs stay retired.
No vulnerable historical lock is copied into a new tracked requirements file.
The old lock and implementation remain available in the fixed Git history.

`collect()` can still write allowlisted evidence copies. Its authority readback
uses detached bytes and immutable read-only SQLite snapshots. Unknown exits,
sidecars, invalid source admission or read errors retain `UNKNOWN`; they do not
recover or recreate authority. Calling this collector is therefore not a claim
that the entire function performs no filesystem writes.

## Actual validation and retained failures

The final standard-library controls were run against the source-v4 runtime
snapshot, with before/after source hashes recorded and model-policy environment
flags absent. Local CPython was 3.12.16 with SQLite 3.55.0.

| Final local selected group | Tests | Result |
| --- | ---: | --- |
| `BaseMaterialTests` | 10 | PASS, zero skips |
| `RuntimePilotTests` only | 12 | PASS, zero skips |
| Historical hosted controls | 35 | PASS, zero skips |
| Stored trial replay | 20 | PASS, zero skips |
| Trial ledger | 25 | PASS, zero skips |
| Assessment | 32 | PASS, zero skips |
| Current profile and retirement controls | 8 | PASS, zero skips |
| **Total selected local controls** | **142** | **PASS, zero skips** |

The native x86_64 environment used SQLite 3.54.1. Its observations must be kept
separate:

- Source-v1: 24 real loader/boundary/tokenizer tests passed with zero skips,
  including real LoRA updates and immutable-backbone checks. The source-v1
  ordinary entry, profile and assessment groups also passed (4, 8 and 32 tests).
- The same native source-v1 run did **not** wholly pass: the ledger group reached
  its 180-second outer bound, and replay preparation reached its original
  60-second worker bound. The complete native ledger/replay acceptance remains
  open. No business threshold was enlarged to obtain a passing result.
- Source-v2: the new tiny GPT2 safetensors comparison failed. A bounded diagnostic
  observed `sdpa` on construction and `eager` after restoration, while every
  `state_dict` tensor matched exactly. The fixture was corrected to use explicit
  `eager` on both sides; exact weight and exact output comparisons were retained.
  Its single corrected source-v3 test passed.
- Source-v4: the complete five-test ordinary-entry module passed with zero skips
  after the material-rejection ordering fix, including the corrected GPT2 case.
- A later resource read observed substantial I/O pressure. Different SQLite
  versions and later pressure snapshots do not prove the cause of the earlier
  timeouts. The original runtime unit was inactive/dead with an empty control
  group, and no same-account process whose working directory remained under the
  original task source/test directories was observed. No signals were sent.

Initial missing-ensurepip and dependency-transfer/index failures, intermediate
local fixture/import/indentation failures, the native timeouts, GPT2 failure and
the default material-rejection regression are retained in the evidence inventory.
Successful later observations do not erase them.

## Reproducible selected check

Use the qualified isolated CPython 3.12 CPU environment and the canonical lock.
The following entry is deliberately opt-in and selects only the new 24 loader,
5 ordinary-entry and 8 profile controls:

```sh
TRNM_TRANSFORMERS5271_TENSOR_TESTS=1 python -B scripts/ci/check_model_runtime5271_cpu.py
```

It establishes the offline policy and checks the package/lock profile before
loading optional test modules. It refuses a changed selection, zero tests or any
skip; failures and errors are reported by name, with qualification fields false.
The standalone import check is:

```sh
python -B scripts/llm_runtime_pilot.py cpu-runtime-check
```

The combined 37-test entry was added for exact-commit post-publication checking.
Before publication, only its missing-opt-in CLI refusal and syntax were checked;
the combined entry itself has not yet run. Individual group results above must
not be relabelled as its complete execution. No broad workflow was changed and
no complete `protocol-contract` or GitHub required-check success is claimed.

## Remaining integration scope

The existing source export lists in `llm_inherited_runtime.py`,
`llm_cell_host_handoff.py` and `llm_cell_release.py` do not automatically gain the
new loader and locks. Inherited/neural worker startup policy, complete Cell
export closure and a full Hepta release therefore remain unqualified. GPU
profiles are not migrated by this CPU increment.

A new hosted campaign still requires a separately reviewed namespace and entry;
the historical one is not reopened. Full pretrained evaluation, usefulness,
distributed owner/revocation/FinalUse closure, production activation, native
ledger/replay completion and required hosted checks remain separate gates.
Version-range exclusion and package installation are not automatic dismissal of
GitHub alerts or a security certification.
