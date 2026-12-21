# Cell-scale derivation and explicit ext4 normal-run evidence

This is a research/evidence increment on the published R3 source parent.
It changes no production runtime. The source gates and native runs are tied
to their recorded exact commits, patches, binary hashes and environments.

## Cell-scale result

The conditional derivation is in
[the research note](../../docs/research/CELL_UNIFORM_SCALE_20261221.md), building
on [the asynchronous-parent bound](../../docs/research/CELL_ASYNC_COMPOSITION_20261221.md).
The new run contains all 387 fixed diagnostic constructions: 3 analytic,
128 positive-definite quadratic, 128 indefinite quadratic and 128 smooth
signed-logcosh cases. Independent reconstruction uses scalar arithmetic,
Fraction and closed-form 2x2 norms, with no generator import or NumPy.

Full-step acceptance was 82/101/42; directional-curvature scaling accepted
104/112/71. Actual gain was lower than the full step in 47/20/43 of the latter
accepted groups. Maximizing a valid lower bound does not maximize actual gain.
These are conditional synthetic results, not empirical success probabilities,
real Hepta training, generalization or usable model-update throughput.

The exact generator and preregistration are frozen. Post-run clarifications
of the multi-round conditions are separately recorded in proof_review_amendment.
To recompute from the saved inputs, from this directory:

    gzip -dc cell_scale/uniform_scale_result.json.gz > cell_scale/uniform_scale_result.json
    python3 cell_scale/independent_uniform_scale_review.py

The independent check requires only Python's standard library. Regenerating
the constructed inputs uses the recorded NumPy version and seed in
uniform_scale_experiment.py; it is a separate operation from reading the
frozen data. The exact command, source hashes and execution receipt are retained.

## Explicit ext4 cohort

The same R3 binary completed the original 36 observations, 42 JSON rows,
180 publication parents and 1620 child calls once under the original budgets
and injected one-way latency. The workload environment points TMPDIR at a
prechecked ext4 directory. Actual native SQLite file descriptors and their
device identity were observed; the bounded external metadata probe and its
scope are part of the preregistration.

The raw data, all materialized-source manifest records, prior/current file
system metadata and independent Owner/subphase/path-I/O results are retained.
The source manifest contains 3408 materialized records; omitted sparse paths
were not certified. No additional native run is hidden in the recomputation.
For the subphase and I/O checks, from this directory:

    gzip -dc storage_ext4/native.jsonl.gz > storage_ext4/native.jsonl
    gzip -dc storage_ext4/tested-source-manifest.json.gz > storage_ext4/tested-source-manifest.json
    python3 storage_ext4/independent_subphase_recompute.py storage_ext4/native.jsonl storage_ext4/tested-source-manifest.json replay-subphases.json
    python3 storage_ext4/independent_io_context.py storage_ext4/native.jsonl storage_ext4/preregistration.json storage_ext4/actual-tempfile-paths.json replay-io.json

Publication occupied 45.7409% of summed complete-transfer wall in this
cohort; the checkpoint wrapper and FULL commit represented 97.0729% of its
publication wall. Process I/O accounting was nonzero; cgroup io.stat remained
unavailable and was never interpreted as zero. Timing is not exclusive fsync
latency, I/O accounting is not power-loss proof, and this cohort is not a
causal speedup comparison against tmpfs. The underlying local synthetic
transport does not establish WAN, full-model loading or whole-chain readiness.
