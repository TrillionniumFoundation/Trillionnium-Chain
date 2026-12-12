# V3 reader: complete historical source read

**The complete fixed-948 source read passed. The ML-DSA 0.1.3 provider gate remains HOLD.**

This compact record preserves the actual historical source observation at
commit `948770dc3cc30e242afe8981d6940780ee961784`, tree
`320ee2bc1aa9806e132313943be7848a879c8ce2`. It closes one concrete engineering
question: can the new reader process the entire declared historical corpus
without silently shrinking it to fit a single batch?

| Scope | Paths | Unique blobs | Bytes by path | Unique blob bytes |
| --- | ---: | ---: | ---: | ---: |
| Preserved declared source set | 2,676 | 2,447 | 216,662,159 | 213,471,014 |
| Union with seven preserved inputs | 2,680 | 2,451 | 217,264,017 | 214,072,872 |

The complete set exceeds the 128 MiB batch limit. Bounded batching read every
object; no path was removed. The largest actual blob is 4,194,304 bytes, within
the 4 MiB individual limit. All observed Git content identities and SHA256
values were read, the current V2 map matched the actual tree, and 267 current
implementation paths satisfied the preserved PQ coverage rules.

## Original observation and scope

`FIXED_BASE_COMPLETE_READ.json` is the unchanged program-created original result.
The observation ran from 2026-12-10 16:00:38.848766 UTC to 16:00:43.158478 UTC.
Its elapsed time is not a throughput benchmark. `FIXED_BASE_CONTENT_IDENTITIES.json.gz`
retains every path, actual Git blob, mode, SHA256 and byte count losslessly.
`PRESERVED_INPUTS.json` extracts the seven original V1/V2 input identities.

`ORIGINAL_EXECUTION_OBSERVATION.json` clearly distinguishes the original
program-created result from the separately transcribed tool terminal: local
exec session 58335 completed with exit 0. The full original tool-response
envelope and inline command source were not retained. The later verification
command below is a reproducible readback, not a reconstructed original command
or a claim of independent execution attestation.

The earlier Mac size probe failed because its partial clone lacked a required
historical object while lazy fetching was disabled. Its original terminal,
stdout and stderr are preserved under `previous/`. A later successful local
read does not turn that failure into a pass or identify a new native result.

## Source provenance

The actual committed tree supplied the object IDs. Existing canonical Git
objects were read from the authorized local source; only four missing actual
objects were fetched through the canonical GitHub file API at the complete
fixed commit. Each decoded original matched the actual tree and API blob ID,
then received an independent SHA256. `OFFICIAL_OBJECT_RECEIPTS.json` preserves
those original receipts and canonical URLs. Only the agent's private object
store was completed; source contents were never synthesized from expected pins.

The full acquisition checkpoint remains separately retained, including complete
API responses, the original availability inventories and the four-object pack.
`ACQUISITION_CHECKPOINT_FILES.json` preserves its exact file inventory and hashes.
This package omits duplicate originals already addressable by the fixed Git
snapshot. It does not need the original `/dev/shm` path for verification. Missing
Git objects produce failure; the verifier does not fetch them or modify Git.

## Recheck

From a checkout containing the published reader bytes and the fixed historical
Git objects, run:

```text
python3 -I -B evidence/pq-provider-v3-fixed-base-read-20261210/verify_baseline.py --repo .
```

The verifier checks this package's file inventory, pins the exact reader
SHA256 `b797c42470f39188f2a3d671c01aef9cc78e692b705e08966111a14c471d5078`,
reads actual fixed-948 tree entries and all required blobs, compares every
recorded identity and total, and applies the unchanged coverage rules. Git
replacement objects, lazy fetching and credential prompts are disabled by the
reader. It executes no Cargo command, package build script, cryptographic
provider, model, query or network request. `PACKAGE_READBACK.json` records the
separate packaging verification; its carrier checkout is not certified as a
new provider source snapshot.

No 0.1.3 execution config is supplied here. Complete lock/feature metadata,
actual execution commit/tree/platform/argv/cwd and original receipts still need
their own full correspondence check. All qualification fields remain false;
the lifetime failure bound remains null. This result proves neither ancestry,
remote execution authenticity, native memory erasure, whole-system PQ security,
useful model evolution, P2P availability nor throughput. Old V1/V2 evidence and
qualifications are not transferred to another commit or campaign.
