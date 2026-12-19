# Worker procfs child-list values

`proc_children.hepta` implements the retained `child_ids` operation's complete
single-file token loop: whole-input UTF-8 validation, Rust Unicode whitespace,
unsigned 32-bit parsing in original input order, and the numerically ordered
unique IDs produced by its `BTreeSet`. The loop is taken unchanged from the
active [`command_runtime_exec.rs`](../../../trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs).
Zero, a leading plus, leading zeros and the full `u32` range retain the original
semantics. An invalid later UTF-8 byte precedes an earlier numeric error because
the original validates the entire string before iterating its tokens.

The byte operation does not acquire directories or descriptors. Its caller must
own the actual task-directory iteration, bounded children-file reads, monotonic
deadline, cross-file set, changed-task handling and process lifecycle. An empty
decoded file is not evidence that a complete process-tree scan has finished.

## Private native ABI

The export is `f0(input:readbuf, output:mutbuf, scratch:mutbuf) -> u32`.
Input is the raw children-file content with no framing. Its maximum is the
original `read_bounded` limit of 1,048,576 bytes. Success writes a little-endian
`u64` unique count followed by that many ascending little-endian `u32` IDs.
The output suffix and unused scratch suffix remain unchanged. Every refusal
preserves both complete mutable buffers; no partial set is published.

All numeric conversions finish before either capacity check or scratch writes.
Let `S` count successfully parsed tokens below 10,000, including duplicates, and
let `L` count all other tokens, also including duplicates. Required capacities
are deliberately conservative and are checked before collection:

| Buffer | Required bytes |
| --- | --- |
| Output | `8 + 4 * (min(S, 10000) + L)` |
| Scratch | `(1250 if S > 0 else 0) + 4 * L` |

Supplying 1 MiB for each mutable span always suffices for every valid input
within the original 1 MiB read limit. Small IDs use a 10,000-bit set. Each large
ID needs at least five ASCII digits, and adjacent tokens need at least one byte
of whitespace. Therefore `L <= floor((input_bytes + 1) / 6) <= 174763`.
Scratch never needs more than 700,302 bytes; even the conservative output bound
is at most 739,060 bytes. Repeated small IDs do not consume array entries.
These bounds preserve the existing native compiler and mutable-buffer limits.
They do not introduce a limit on the number of tasks or their aggregate set.

The large-ID array uses in-place heapsort, followed by adjacent deduplication.
This takes `O(L log L)` comparisons and does not depend on hash-table collision
behavior. The small-ID bitset is emitted first, followed by the sorted large
IDs. No returned count or ID depends on pre-existing scratch bytes.

| Result | Meaning |
| --- | --- |
| 0 | Complete ordered unique set published |
| 1 | Original whole-input UTF-8 error |
| 4 | Original empty integer category; the token iterator does not normally produce an empty token |
| 5 | Original invalid unsigned-integer digit |
| 6 | Original positive unsigned-integer overflow |
| 100 | Input exceeds the original bounded-reader extent |
| 102 | Valid input but insufficient conservative output capacity |
| 103 | Valid input and sufficient output but insufficient scratch capacity |

The existing exact integer and whitespace functions are explicitly selected in
[`components.json`](../../components.json). The
[authoring input](authoring/proc_children.py) is translated into HIA by the
[checked generator](authoring/generate_proc_children.py); it is not a runtime
implementation. Both stock native emitters execute the resulting HIA. The
original compiler limits, helper functions and frozen proc-identity component
remain unchanged.

## Original and native qualification

[`test_worker_proc_children.py`](../../tests/test_worker_proc_children.py)
hash-binds the active original Worker source, selects the exact loop inside its
complete `child_ids` function, and inserts that unchanged loop into the
[Rust byte transport](../../tests/rust_worker_proc_children.rs). The repository's
pinned Rust compiler executes the original UTF-8, whitespace, integer and
`BTreeSet` operations. It does not call a handwritten parser or a Python model.
The native runtime never invokes Rust or a host parser.

The corpus includes all Rust whitespace characters and excluded lookalikes,
numeric/error precedence, unsorted and duplicated full-width IDs, and genuine
procfs child-list bytes while an owned child is live, unreaped and reaped.
Maximum-extent cases include 524,288 repeated small IDs, repeated large IDs, a
1 MiB leading-zero token, and 165,669 distinct IDs in both ascending and reverse
order. Original errors must precede short-buffer errors. Boundary controls
check refusal atomicity and both mutable-span suffixes.

Set `HIA_WORKER_PROC_CHILDREN_EVIDENCE` to a fresh absolute directory to retain
the compiled original and native binaries, exact raw process inputs and outputs,
per-process receipts, corpus roster, source bindings and final report. Failed
runs are retained even when this variable is absent. Success certifies the
single-file value operation; directory acquisition, cross-file ownership,
descendant cleanup, complete Worker integration and package retirement remain
separate obligations.
