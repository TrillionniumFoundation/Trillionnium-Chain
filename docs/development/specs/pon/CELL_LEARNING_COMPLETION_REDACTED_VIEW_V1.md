# Completed-learning redacted log view V1

## Purpose and scope

The completed-learning fixtures retain original actor JSON and checkpoint bytes.
Their compiler/test stdout was later path-redacted. The historical manifest still
correctly pins the original stdout; it must not be repinned to the public view.

The explicit `trnm-cell-learning-completion-redacted-log-view-v1` adapter binds
one reviewed redacted log to the unchanged original JSON exports. It is an
engineering-fixture view. It does not accept a new execution, authenticate native
origin, certify real model learning, or activate a production route.

## Source and byte identities

| Material | Retained identity |
| --- | --- |
| Original Hepta source | `34eacaec1c94032f4980807e4a6f7c3516a7dafc` |
| Original Hepta tree | `fdfed48155d664ef3f56c84a6972f2d746e46587` |
| Chain archive before redaction | `ab622d2203aca8e1ac69439f82a5e1747a79c9b5` |
| Path-redaction commit | `fe2b5fb71522a19362b4eed729b3bf73a09a2be9` |
| Original stdout SHA256 | `dd87a08e99c8fd1f9d4aa3fff7032d71f8b429574cc8e590098af22245f4003e` |
| Original stdout Git blob | `05036df3f716918412455ebbad4cbafbbac0c091` |
| Original stdout bytes | 144,143 |
| Redacted stdout SHA256 | `f5469040f3f54e4e65b62edf3224ca7e5c7e444ce20b8aa0f824ba2ec4214bdf` |
| Redacted stdout Git blob | `ca3de1bc50555b80a51b8857e2c1953486a2c0d9` |
| Redacted stdout bytes | 135,708 |
| Unchanged V1 fixture manifest SHA256 | `20494674f908eb9b2565a561b5a5567abb5666b6fdfa450f8e89daf02dec31e7` |

The original log is available from the pinned Git archive and matches the
manifest's original digest. A byte comparison with the redacted version found
154 changed lines: each change replaced exactly one absolute host path with
an existing `/redacted/host-path-` token and preserved every other byte on the
line. All ten exported JSON records are byte-identical to the original records
and to the original manifest's export-file digests. Every record starts 8,435
bytes earlier in the redacted view; every record length is unchanged.

These are new read-only recovery observations. They do not replace the original
execution record. The original collector's JUnit-path failure remains a failure;
the separate original reconciliation and five native actor controls retain their
documented scope. No native actor or model execution was repeated for this view.

## Validation contract

`scripts/cell_learning_completion_redacted_view.py` requires the caller to
select the new schema explicitly. It accepts only exact bytes for the frozen
original manifest and exact bytes for this reviewed redacted projection. There
is no caller-supplied replacement digest, automatic repinning, alternate-log
fallback, or broad path-sanitizing rule.

The adapter requires the complete ten-record roster, unique phase/kind pairs,
the exact original per-record lengths and offset relationship, and each original
export digest. Its returned capture positions refer explicitly to the redacted
view. It returns a fresh result and cannot mutate the original manifest.

Private path prefixes, changed projection bytes, changed JSON numbers or field
order, missing or duplicate exports, duplicate JSON keys, altered original
manifest fields, and unknown profile selection are refused. Exact byte pins are
intentional: semantic JSON equivalence does not establish original byte identity.

The original completed-learning test continues to check every stored fixture's
original digest and every captured JSON slice. It now selects this exact public
view and uses its capture offsets, including for missing/duplicate-export
negative controls. A standard unittest `load_tests` hook includes the new view
refusal suite in the existing CI entry, so its checks are not local-only.
Native checkpoint decoding, continuation rules, receipt
binding, authority limits, and all existing model/production refusal flags are
unchanged.

## Validation and publication boundaries

Run the required preflight and the focused controls:

```sh
bash scripts/project-preflight.sh
python3 scripts/test_cell_learning_completion_redacted_view.py -v
python3 scripts/test_cell_learning_completion_join.py -v
```

The original manifest, redacted stdout, native-run records, and all frozen
V2–V14 source-publication metadata remain byte-identical. A changed test source
and new source paths still require the repository's explicit successor source
review before commit/push qualification. A local passing test is not that
publication gate and is not private-original evidence qualification.

The replay adapter never publishes the archived original host paths. Its scope
is limited to the frozen fixture and must not be treated as a general evidence
redaction verifier or a production trust mechanism.
