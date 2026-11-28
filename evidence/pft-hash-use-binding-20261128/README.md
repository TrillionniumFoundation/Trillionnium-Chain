# PFT export hash-use binding repair

The current PFT candidate at `dd6f8e1ed86fb0f850cd9f52aeb6b5baed0438b1`
has tree `27cd5cac1c2757d99fe2dbe3358d02d836e36419`. The local reviewed
commit `fab9ac22840b374bd1d10aa00093bf78dadfaaa1` has that same tree.
The original hosted CPQ1 job `140963870485` stops at the hash-purpose controls.
Its complete downloaded log is retained in the raw observation envelope.

## Source review

The hash-use manifest still pinned the earlier 37,947-byte `lib.rs`. Removing
only the current source's 447-byte block declaring four PFT modules recovers
the exact prior SHA-256
`baafb16f125fda88b09d2342a0b6badb253497742c9a106921e8416e930f108d`.
`SOURCE_REVIEW.json` retains that block, the old/current identities and the
exact five changed source-file identities.

The other 30 declared files match their previous pins. All 19 use declarations,
attack games, encodings and qualification values are identical; their semantic
digest remains `29189f8e96a255472577479d46204b2b403a1f8e27806da6aa616e417ced0b5b`.
The current correspondence follows the reviewed manifest, reader and existing
sole plan. It still declares 2,642 paths, retaining all 2,613 original pins,
53 reviewed replacements and 29 additions. No Rust implementation, test,
workflow, Cargo dependency, limit, namespace or frozen corpus is changed.

## Actual local observations

The unchanged-source reproduction ran all 33 original hash-purpose controls:
31 passed, one errored and one failed. After the five-file metadata repair:

| Original command | Observed result | Command wall seconds |
| --- | --- | ---: |
| `test_hash_use_contract.py -v` | 33 passed | 0.190831153 |
| `hash_use_contract.py` | 31 files / 19 uses checked; HOLD | 0.052374650 |
| `test_pq_corpus_current_v2.py -v` | 18 passed | 0.175459562 |
| `test_cpq1_current_gate.py -v` | 8 passed | 0.184726218 |
| `cpq1_current_gate.py` after exact input restoration | 2,642 paths checked; HOLD | 0.785323556 |
| `refresh_distributed_source_inventory.py --check` | passed | 0.074078582 |

The first full current-CPQ invocation refused because the sparse source lacked
`qualification/full-pq-r3/README.md`. Its original failure is retained. The
follow-up restored that exact original Git blob
`66d63977a072bc53b4843361163b528d822cc1a2` and the existing account-evidence
README blob `2885a560883ff59e67411e8bec5813d2f132587a`; neither is a source
change. The unmodified original CPQ entry then passed.

The first command sequence independently hashed 6,551 materialized tracked
files before and after; all bytes were unchanged. The full source snapshot,
every command's stdout/stderr and counters, both original failures, original
hosted log and input-restoration receipt are retained. Source observations
precede this evidence envelope; they do not claim a later commit's CI result.

## Reading the retained bytes

`OBSERVATION_INDEX.json` gives the encoded, compressed and decoded sizes and
SHA-256 identities, plus the identity of each of the 24 records. To recover the
records, Base64-decode `RAW_OBSERVATIONS.json.zlib.b64`, decompress with zlib,
parse the JSON and UTF-8-encode each record's `utf8` string. Verify its declared
byte count and SHA-256. Every record was read back from the completed envelope
and compared byte for byte with the originals.

These observations establish the repaired source-binding checks. They retain
HOLD, false qualification fields and null lifetime bounds. No Rust compilation,
model execution, cross-user learning, original Hepta FinalUse, public reward,
service-latency or whole-chain PQ qualification is claimed by this change.
