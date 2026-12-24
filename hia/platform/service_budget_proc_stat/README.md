# Owned Linux task stat data projection

This qualification-only native decoder projects the stable numeric observations
of the original [owned-child diagnostic](../../../scripts/llm_runtime_rss_diagnostics.py)
from the real kernel task-stat byte stream. It does not enumerate procfs, own a
PID or pidfd, decide process state or cleanup, take an RSS-budget sample, and
cannot satisfy the original four-second service acceptance gate.

The private ABI accepts a bounded Linux stat row (24..65536 bytes with a final
LF), an output loan and unused scratch. It finds the **rightmost** close
parenthesis: real comm bytes can contain spaces, parentheses, and even a newline.
For the selected original fields the decoder reads positive PID, nonnegative
PPID, one ASCII state letter, flags, starttime ticks, virtual bytes, and signed
RSS pages. Unsigned values use checked decimal accumulation and RSS accepts
the complete signed-i64 extent. Non-observed fields are skipped as delimited
tokens; no complete arbitrary procfs grammar is claimed. Success (0) publishes
seven little-endian 64-bit words in the order above (state is its ASCII byte;
rss_pages is two's complement), stores nothing beyond the 56-byte record, and
does not write scratch. Shape/range failure (100) and valid-but-short output
(102) leave all loan bytes unchanged.

The mandatory finite test anchors one genuine three-thread child using its
exact pidfd and the unchanged original namespace/leader/member diagnostic.
It compares real retained stat rows through that original diagnostic and
both native emitters, including two comm names containing false closing
parenthesis and state tokens. The diagnostic also observes the genuine
exited-but-not-reaped leader before the original child is actually reaped. Separately labelled edge controls exercise u64
and i64 boundary values, short/malformed frames, and untouched buffer suffixes.
The test uses only its own child, performs no cgroup or production changes, and
never treats a diagnostic or a host read as the missing historical RSS sample.
