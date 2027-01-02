# FieldTask recovery and independent NumPy readback research

This directory records the completed fixed-workload experiment and its recovery history. It does not register a new production profile or change native loading, HIA, payment, consensus credit, or model-quality gates.

## Product baseline

The nine product files are frozen at Chain commit `881370f8639256a27357b2073c1869d9abf5a7cd`; their application profile SHA256 is `d7c243e310c784dac0a06bc613490580db8e18af41ecc015e6a26a0ab8db81b9`. This research publication only adds this directory.

## Contents

- `reports/`: the completed recovery and timing report, plus a subsequent source-based cost/KKT review when present.
- `recovery/`: exact source of the four real-data functional recovery tasks.
- `vector_readback_study_v1/`: independent reader, small mathematical controls, preregistered plans and exact measurement harness sources.
- `evidence/`: binary evidence bundle with original replay tasks/results, receipts, complete timing samples and interrupted-attempt records.
- `SOURCE_MANIFEST.json`: exact byte identities and original local provenance for published sources and evidence.

## Observations and limits

Recovery tests passed 14 cases. Four real-data tasks passed; the 1,000-row zero-parent update reproduced the frozen selected artifact exactly. Only training labels and four validation inputs were consumed; no test or validation labels were used.

The successful cost attempt measured each of producer/scalar/vector once for warmup and five times for timing on each of four unchanged tasks. It completed 72 operations, 12 fits, 48 numerical readbacks and 24 SVD calls in one process. Earlier executor interruption preserved 20 completed operations separately. Samples from different environments are not combined.

The research vector reader reuses contract validation but not producer or scalar numerics. It shares NumPy/linked numerical infrastructure with the producer. Its SVD rank-admission rule is explicitly distinct from the frozen scalar MGS rule. Existing tolerances are not loosened, and no research success earns additional consensus credit.

## Reuse and replay

`vector_readback_study_v1/vector_readback_v1.py` exposes `verify_result_vector(task, result_raw)`. Put this directory and the frozen repository `scripts` directory on `PYTHONPATH` when importing it or running the small mathematical fixture driver.

The recovery/benchmark scripts are exact experiment source snapshots. Their absolute workspace paths, frozen producer hashes and retained artifact paths describe the executed environment; they are not advertised as location-independent command-line tools. Do not silently edit those snapshots and present new measurements as the original run. Create a new named protocol/output directory for an authorized replay.

The incomplete attempt used `run_fixed_workload_benchmark.py` and `launch_benchmark.py`. The successful infrastructure recovery used their `attempt02` variants, the same numerical source and data, a separate output directory, and progress heartbeats. The common reader and cold-import probe have identical bytes in both attempts.

Raw large JSON outputs are retained inside the evidence ZIP. The original 9 product files remain in their existing paths, without duplication or modification here. The ZIP is published in its own commit, and textual publication batches stay below 500 added lines.
