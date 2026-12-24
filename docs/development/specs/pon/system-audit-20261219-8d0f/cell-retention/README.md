# Conditional Cell retention and repair interface

The [complete Chinese derivation](Cell_Retention_Repair_Contract_20261219_ZH.md) connects distinct-index failure episodes to a completed-repair service guarantee. It is a conditional application of standard deterministic network calculus, with primary references in the document. It neither implements a new repair protocol nor measures real network service constants.

For one fixed `(n,k)` codeword, an initially complete recoverable set and an empty repair queue, the statement counts weighted losses of distinct currently available indices. Recovery counts only after content/version validation and timely service are restored. A finite-prefix service premise, local finiteness and a closed-window counting argument avoid assuming perpetual recoverability as a premise of its own proof. FIFO or an independently bounded reordering delay, packetization, full validation/publication, shared resource allocations and finite-horizon closure remain explicit obligations.

The sufficient condition uses real but currently unknown completion-service and failure-envelope parameters. Failure to satisfy it is not itself observed data loss. No WAN bandwidth sample, component median/p95, repeated local handle access or build result supplies those worst-case guarantees. The 13 open joint obligations and 18 unknown parameters remain open; production and long-term availability qualification remain false.

## Retained versions and reviews

The [independent mathematical review](independent-review.json) and [Root review](root-review.json) bind the earlier 10,973-byte document with SHA-256 `acfbbf2a17cc5c2382a0ca352ed75ec568583e88fd45b98d8cf4c90d9c0db6ce`. Their historical fields, including the earlier pending review field, are preserved verbatim. The later Root review does not retroactively rewrite that first receipt.

The current document is 11,131 bytes, SHA-256 `43bb1a09d165f7288ac1f22135dc7a30f27ef2b6e9fd24fdefcc9453f3a039da`. Its [final observation-status addendum](final-status-addendum.json) binds the sole subsequent edit: the final engineering paragraph now acknowledges the actual six-case / thirty-checked-call local observation. The mathematical premises, proof and unknown parameter boundaries are unchanged. This update does not claim a long-lived repair experiment.

The separate [resident-hot result](../../../../../../evidence/resident-hot-colab-20261219-8d0f/COLAB_RESULT.md) contains that completed local observation and its original packet. It establishes no parameter of this repair-service contract. [manifest.json](manifest.json) binds the exact retained document and review bytes; repository source pins separately bind the publication.
