# Independent review: resource-to-delivery interface

Inputs: derivation SHA256 `94433f714f2ea2bb1dfe0098ff1e84898db6c6b0f573496e5feb6359e71d8779`; script `05ab15e66b0b12b7b8c9f5f4fe93993af60cfca2ca0d8d8c091496f94cd51997`; arithmetic artifact `745b36447c81cae5657e0d9a4c0cc5dd242cda7be5ae85bd416211f515473708`. This is conditional mathematics, not a network experiment or a new theorem.

The continuous algebra is correct under the common-flow service/arrival hypotheses. Concatenation requires the same cumulative responsibility stream. The finite rate-latency curves convolve to minimum rate and summed latency: positive parts give the lower bound and allocating all excess time to a minimum-rate stage attains it. Actual service may exceed this guarantee curve.

With alpha(0)=0 and the stated positive-time burst envelope, backlog is bounded by sigma+rho*L and virtual delay by L+sigma/R when rho<=R. Right limits correctly handle zero-time bursts. At rho=R the ideal bound is finite but has no margin. For rho>R, an admissible minimum-rate server and sustained arrival stream can have growing backlog; this does not imply that every faster real server overloads.

Per-task completion needs FIFO or a proved resequencing/starvation bound already included. Bytes/s, proof calls/s and tokens/s need a deterministic common-unit conversion. Copies, retries, failure work and initial inventory cannot disappear at stage boundaries. The text correctly refuses to infer guaranteed R/L from a median, p95 or sample maximum.

Two scope clarifications should be explicit. Normalize A(0)=D(0)=0 after removing a common completed baseline, or state a separate initial-backlog model. The displayed service inequality at time zero already forces zero backlog; merely counting old work is not enough to admit arbitrary backlog under this formula. Also, if G guarantees service only through finite time T, completion of an arrival at t requires coverage through t+Delta, or restriction to t<=T-Delta. Service up to T alone cannot establish completion of arrivals near T if behavior afterward is unbounded. The expanded interval needs the corresponding risk budget.

The finite-event risk union requires no independence. Bounding P(bad_consensus intersect G) plus P(not G) is correct, and a proved conditional bound is sufficient. Repeated/adaptive windows still need one valid lifetime budget; a successful execution does not establish these probabilities.

Independently parsed and recomputed all 104 convolution rows, 144 bound rows and 16 overload rows with exact rationals; all values match. `resource_delivery_independent_review.json` records the input hashes and result. No actual minimum service, initial-state bound, quantum/resource reduction, native delivery bridge or production qualification was established. The 13/18 open state remains.

## Clarification follow-up

Read the revised zero-origin and finite-window clauses directly. Document SHA256 `55302f20386f2ea8f3f33765444030bc86b46e74fe390754cad368c284932c96` explicitly sets A(0)=D(0)=0; service guaranteed only through H covers arrivals at t<=H-d, and admission through T requires service/availability and its risk budget through T+d or an equivalent drain guarantee. It also fixes d from the contract in advance. These clauses resolve both review comments. The rebound arithmetic artifact SHA256 `0853bb32ac7376ab19b5020ecc5c30f4a11d25472d96a5f6007c993415886928` matches this document and retains counts 104/144/16; no redundant full arithmetic or native experiment was rerun for this textual follow-up.
