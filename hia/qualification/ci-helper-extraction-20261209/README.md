# Exact CI helper extraction and source binding

Eleven existing inline script bodies are now shared helpers. Seven Node/Pool
bootstrap steps use the 749-byte
[pool compiler helper](../../../scripts/ci/bootstrap_native_hia_pool_compiler.sh);
four existing original Linux Rust installer steps use the 636-byte
[installer helper](../../../scripts/ci/install_original_linux_rust_1_95.sh).
Each helper is byte-for-byte equal to every replaced original body at its call
sites. The bootstrap variant retains its original error text. Sourcing the
helpers preserves shell failure propagation, working directory, environment
exports and the existing GitHub environment/path writes.

[The complete YAML comparison](applied-exact-equivalence.json) expands the new
calls and obtains exactly the original `8ae74a6b` workflow structure. All jobs,
step names/order, commands, dependencies, permissions, runners, time limits and
retained artifacts are unchanged. All 84 native compiler admissions and all
36 mandatory component groups remain required. The workflow decreases from
489,375 to **480,444 bytes**, saving **8,931 bytes** under the unchanged
490,000-byte maximum and leaving room for the next required owner group.

## Independently found source omission

The candidate and first applied 23-method runs passed. Independent review then
called the actual qualification source function and found that neither new
helper was captured. Their former inline bytes had been bound through the
workflow. The passing early tests therefore did not close source provenance.

[The first independent review](independent/review-v1.json) records the exact old
source hash and both missing paths. The existing helper identity test was then
extended to require each helper's exact digest in the actual source map.
[That test really failed](omission-regression/report.json) on the unchanged old
roster. Both explicit helper paths were added to `hia.tools.qualify.sources()`;
the existing source comparison and refusal rules were retained.

[The repaired independent review](independent/review-v2-repaired.json) verifies
both current map entries, all five changed inputs, the eleven original bodies
and all admission counts. The reviewer also retains a separate initial review
driver mistake: an assumed `ubuntu-latest` was rejected; the actual explicit
`ubuntu-24.04`, Bash and `chain` working directory were then checked. No product
source was changed to accommodate that reviewer assumption.

## Final complete controls

[The final 23-method gate](final-controls/report.json) passes in **73.726
seconds**, or 74.112402 seconds including its wrapper. All 456 watched source
files have identical before/after identities. It includes actual shell receipt
and failure propagation, missing/duplicate/reattributed compiler admissions,
original preparation/installer roster checks, exact helper bytes and source
membership, complete PQ receiver/retention checks, and the existing typed-store
and M05 transport/refusal controls. The actual complete raw streams are retained.

[The source identities](source-identities.json), [review manifest](review-manifest.json)
and [publication review](publication-review.json) bind these exact final bytes.
Earlier candidate/applied success and the reproduced omission are distinct
observations and have not been relabelled as the final repaired gate.

Native business owners, original Rust code, Cargo graph, profiles and tests are
unchanged. This is workflow/source-provenance qualification, not a new native
runtime or hosted full-workflow result. The inventory remains 537 kernels,
169 foundations and 945 HIA files; all nine project gates remain open and all
26 original packages remain retained.
