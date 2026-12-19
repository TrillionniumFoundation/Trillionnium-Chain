# Conditional derivations: independent follow-up review

This is a read-only mathematical/document review of the exact revised inputs below. No production source, native test, model execution, network experiment, or qualification gate was changed or run.

## Input identities

| Input | Bytes | SHA-256 |
| --- | ---: | --- |
| cell_failure_domain_derivation.md | 3520 | 298f009a8ee1bafbcbb42b7f26380e7f5c8ba820a6c54ffb5ffaaf3f858cbd4e |
| hepta_prequential_adoption_lemma.md | 9638 | cef0d1382a0a94d3d7a3b49508b6436bc6d6cfd44a537ff85e8a8d91efa54df8 |

## RS(6,4) revision

The new text correctly scopes the count equivalence to one valid codeword, distinct authenticated indices, nonoverlapping placement, whole-domain failures, and timely full delivery by surviving domains. It separately requires decoding within resource budgets. The added partial-loss count and cross-domain replica distinction resolve the earlier modeling ambiguities. No probability or storage arithmetic changed; the prior independent exact-Fraction enumeration therefore remains applicable to those unchanged numerical statements.

## Prequential revision

The added betting, sampling, and complete paired-result disclosure order correctly makes the information-boundary obligation explicit. The text no longer treats marginal i.i.d. sampling as sufficient after arbitrary current-task or correlated parallel information is disclosed. A concurrent implementation still has to prove the conditional null in its actual filtration; the revised text accurately leaves that obligation open.

The expected versus pathwise alpha-budget clarification is mathematically correct: the unconditional countable union bound only needs the proven expected total budget, while a pathwise cap is a stronger auditable protocol promise. Adaptive proposals and lack of inter-proposal independence are treated consistently with conditional validity.

The new telescoping statement is correct for a single continuous parent-to-child lineage evaluated by the same fixed bounded utility: if U_j - U_(j-1) >= delta > 0 for j=1,...,J and all U_j are in [0,1], then J*delta <= U_J-U_0 <= 1-U_0. Thus J <= floor((1-U_0)/delta). This counts actual steps along that lineage, not all repeated adoptions, discarded branches, or rollbacks across which the sequence does not telescope. The phrase “all generations” naturally suggests that scope, but explicitly saying “a continuous parent-child lineage” would prevent a protocol reader from summing branch/reorg events. False statistical acceptances also do not satisfy the premise of real improvement; the revision already conditions on true gains.

No mathematical blocker remains in the revised conditional results under their stated scopes. They do not establish production implementation, sampling honesty, model-quality guarantees, or consensus qualification.
