# Binary64 standalone scalar mathematical differential (2026-12-27)

This isolated observation covers exactly the unchanged Binary64 mathematical component and all 12 scalar exports. It uses the upstream x86-64 Direct emitter at the original pinned Hepta revision. The Chain component manifest confirms that this mathematical source imports no other components. The separate standalone harness does not invoke or qualify the Chain-wide component-manifest admission path. No source, migration registry, default backend, release, or existing test-discovery policy changes.

Two independent bounded corpora ran against the freshly emitted native library:

* Four public scalar arithmetic functions: 318,781 comparisons (9,432 unsigned conversions, 103,165 additions, 103,165 products, 103,019 divisions). Exact integer/Fraction round-to-nearest-even expectations also agree bit-for-bit with the host Python binary64 arithmetic for all these rows.
* Eight internal mathematical helper functions: 223,734 comparisons, using the original frozen independent integer/Fraction reference and corpus from the prior standalone qualification. Its corpus and observed stream digest match the retained historical digest.

Total: 542,515 returned scalar comparisons, zero mismatches. The actual emitted library hash, exact pinned source identities, result stream hashes and counts are recorded in `observation.json`. The result is a finite standalone numerical observation, not full signed IEEE-754 qualification.

To replay from an independently verified Chain checkout and the pinned clean Hepta checkout, use a fresh existing output directory:

```sh
python3 -B hia/qualification/binary64-standalone-twelve-scalar-v1-20261227/replay.py \
  --chain-root /absolute/chain-checkout \
  --upstream-root /absolute/hepta-checkout \
  --output-dir /absolute/new-empty-output-directory
```

The script verifies the mathematical source and component manifest blob IDs, the hash of the historical helper reference, and the upstream revision. It emits a fresh local library and observation; neither a compiler executable nor a native artifact is distributed here.

**Holds remain:** public byte-oriented f0, original Rust oracle, selfhost compiler qualification, physical ARM64 and whole-chain operation are not established by this experiment. The original Selfhost refusal stays recorded and unresolved. An initial sparse-checkout attempt at the original Chain harness could not satisfy its full manifest path-existence prerequisite; that sparse attempt is not a product-source failure, is not a Selfhost diagnosis, and is not counted as a pass. This standalone result does not relax any such prerequisite, change any operational rule, or establish production activation.
