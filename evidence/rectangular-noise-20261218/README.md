# Exact rectangular product-noise observations

This evidence accompanies the [rectangular-noise theorem](../../docs/development/specs/pon/FINITE_WORK_PROFILE_RECTANGULAR_NOISE_V1.md) under the [sole development plan](../../docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md). It concerns independent uniform finite-field matrices only. No protocol, node, network, mining process or training system was executed by these mathematical references.

## Actual observations

| Method | Retained scope | Result |
| --- | --- | --- |
| Rank-stratified exact rational arithmetic | 2,680 grid cases; additional N64/R8 case | All arithmetic checks pass; 2,034 support-complement equalities and 646 strict internal deficits |
| Direct factor-pair multiplication and output histogram | 13 small-prime-field cases; 619,265 factor pairs | All cases pass and agree exactly with the rank-stratified records |
| Separate proof, source and retained-result review | 175 readback checks; ordinary primality check | PASS; neither experiment rerun |

The rank execution took 1.368234388 seconds and the direct enumeration took 23.395050262 seconds on the recorded local environment. These timings are arithmetic observations, not protocol throughput. The algorithms construct distributions differently, but the direct program also asserts shared rank-count formulas; this is not independence of all mathematical assumptions or operators.

## Immutable source and result mapping

| Retained path | Original artifact |
| --- | --- |
| [Rank reference](../../scripts/pon_rectangular_noise_rank_reference_v1.py) | `rectangular_noise_rank_reference.py`; unchanged executed bytes |
| [rank-result.json](rank-result.json) | Complete exact result, including all 2,680 case objects |
| [rank-receipt.json](rank-receipt.json) | Original execution command, environment, source/result hashes and exit code |
| [direct-reference.py](direct-reference.py) | Original direct enumeration source; unchanged executed bytes |
| [direct-result.json](direct-result.json) | Complete 13-case output and original timing/source hash |
| [reviewed-specification.txt](reviewed-specification.txt) | Exact mathematical draft reviewed before adding publication links and cross-check results |
| [reviewed-input-manifest.json](reviewed-input-manifest.json) | Original draft/source/result/receipt identities |
| [independent-review.json](independent-review.json) | Separate proof and 175-check retained-result review |
| [publication-manifest.json](publication-manifest.json) | Relative publication locations and unchanged raw-file identities |

Absolute paths in original receipts identify the actual execution/review locations; they are not current repository locators. The publication manifest maps those records to retained files. The final specification adds the evidence locations and observed cross-check results while retaining the reviewed mathematical statements. Neither receipt timestamps nor same-host hashes provide independent execution attestation.

## Reproduction without overwriting evidence

The rank reference accepts two create-only output paths. Run it with fresh paths outside this directory, as shown in the specification. It uses standard-library exact integers and fractions; decimal values are only renderings of retained exact rationals.

The direct source is preserved as an observation artifact. Its original entry point writes `root_exact_enumeration_results.json` beside its source. To reproduce it, first copy `direct-reference.py` to a fresh scratch directory and run that copy there. Do not execute it against frozen historical evidence or interpret a new result as the original observation.

Field orders 4, 8, 9 and 16 in the rank reference use finite-field cardinality identities, not arithmetic in a composite residue ring. The direct program uses only primes 2, 3 and 5. The additional current-prime case checks ranks zero through eight and factor-pair normalization; it does not separately sum all 65 ambient rank strata.

## Qualification boundary

The exact theorem is conditional on independent uniform complete factors. It does not prove a winning-nonce law, deterministic hash-output uniformity, an adaptive transcript reduction, work-cost lower bounds, useful model improvement, quantum security or whole-chain safety. All production, independent acceptance, public-WAN and whole-chain PQ flags remain unchanged and false. The original 13 joint obligations, 18 unknown parameters and 16 unknown cost points remain open.
