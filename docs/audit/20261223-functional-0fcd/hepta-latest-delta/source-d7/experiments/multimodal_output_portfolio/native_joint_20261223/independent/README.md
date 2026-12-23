# Independent synthetic known-law audit

This directory contains a Python standard-library checker for the frozen full
`synthetic-joint-control-v1` experiment. It does not import or execute the producer.
All generated files remain under this directory. ZIP members are read in memory;
no archive paths are extracted to the filesystem.

The supported full profile is 2,048 training-seed replications, sample sizes
8/32/128/512 and 41 contexts. It requires exactly 335,872 canonical count rows,
accounting for 57,098,240 observations. Each identity, seed formula, integer count,
row sum and endpoint support condition is checked. The seed schedule is checked;
the random draws producing those counts are not replayed or authenticated.

For each seed and method, the checker derives decisions from the original counts
using direct bounded exponential sums. It then evaluates the selected actions
under the declared synthetic population law. It independently reconstructs:

- Root CE: negative log of the uniform context mean of selected true moments.
- Mean conditional CE: uniform context mean of selected true conditional CEs.
- Training-seed mixture root CE: negative log of the mean root moment over seeds.
- Root and conditional regret, policy bits, wrong-action rates, estimator errors,
  distribution summaries, paired differences, normal Monte Carlo mean intervals,
  and Wilson action-rate intervals.

Floating comparisons use absolute tolerance 1e-11 and no relative tolerance.
Identities, policy bits, integer fields, schemas and record sets must match exactly.
Statistical intervals reproduce the producer's descriptive/approximate conventions;
they are not deterministic error bounds. Fixed always-STOP=-0.2 is reported as an
additional declared baseline without changing the producer or choosing a baseline
from the observed outcomes.

The nine ZIP members must match the exact allowlist. The eight producer manifest
receipts are checked for SHA-256 and byte size; the manifest's own hash and size
are separately recorded in the audit report. The archive and expanded ZIP total
are each capped at 32 MiB. Counts gzip expansion is capped at 32 MiB and root JSON
gzip expansion at 16 MiB, with additional per-member limits in the checker.

Run from this directory, using a fresh output subdirectory:

```sh
python3 -B audit_experiment.py ../cloud/local_fallback/experiment_bundle.zip --output-dir full_local_fallback_audit
```

The deterministic qualification is recorded in `qualification_summary.json`.
`checker_freeze.json` records the checker/test hashes, qualification result and
local freeze time. The author had read producer source and had been told the full
bundle existed and several aggregate results before freezing this checker. This
is not blind preregistration. Local timestamps are not external attestations.

This audit validates synthetic known-law arithmetic and artifact consistency. It
does not establish real multimodal training, quality gains, platform identity or
cloud execution. Provider receipts are separate. The producer's separate numerical
validation battery is hash-bound and its passed flag is checked, but that entire
logsumexp/gradient battery is not independently rerun by this checker.
