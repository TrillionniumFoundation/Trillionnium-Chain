# Structural LF count: independent report renderer candidate
This candidate is distinct from the earlier R4 fused move-and-count trial.
The original copy and all writes remain unchanged. Instead of reading the
complete rendered file body to count LF bytes, use its exact structural
line count and read every original supplied path/basename byte for embedded
LF. The original profile/strategy line count (16/107/117), optional
BRPT0002 semantic marker, two path/name record delimiters and two metadata
records are preserved. All 151 literal IDs and all 122 line dispatch rows
were reconstructed from source; only error-only literal 148 contains an
LF, outside normal rendering. Numeric/date/enum/signature text is LF-free,
and arbitrary valid UTF-8 path/name LF/CRLF/NUL and state3 error exclusion
remain exactly handled by the original byte counter. Original admission,
capacity, copy, fixedpoint convergence and comparison/guard logic stay
unchanged.

Direct and Selfhost actual complete input/output/scratch parity passed
318 normal/business-outcome cases per backend and 45 atomic refusals,
including both report magic versions/states, strategies/workloads,
UTF-8-LF boundaries and numeric domain controls. Existing retained
original stateless fixedpoint test passes both backends (32 cases,
28 original Rust file candidates). In the exact prior historical one-frame
complete renderer harness, original and both native versions have identical
full stdout and file bytes. The one matched native-vs-native cohort has
101 pairs, eight calls per arm, all complete output comparisons. Absolute
median and p95/p99 improve, paired p50/p95 improve, but paired p99 regresses
and five pairs are slower. This is one historical frame only, no new
whole CLI timing or current residual attribution. Candidate remains
isolated evidence, no active or default selection, no production claim.
