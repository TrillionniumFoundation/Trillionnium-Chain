# Callable native Worker proc child-list parser

This archive exports the retained `proc_children.hepta` single-file operation
as `trnm_worker_proc_children_hia_v1`. HIA owns complete UTF-8 admission,
Unicode whitespace, original-order unsigned conversion, sorting, deduplication
and the final ordered child list. The caller owns procfs reads, deadlines,
cross-file set aggregation and process lifetime.

## Borrowed ABI and capacities

[worker_proc_children.h](worker_proc_children.h) declares three disjoint,
caller-owned byte spans in input, output and scratch order. Each span supplies
a pointer and `size_t` length; the synchronous call returns `uint32_t` and
retains no pointer. The object imports no host function, allocates no memory
and makes no syscall. The input remains unchanged.

Input is the complete original children-file byte sequence, at most 1,048,576
bytes. Success returns zero and writes a little-endian `u64` count followed by
that many strictly increasing little-endian `u32` values. Zero, leading plus,
leading zeros, all Rust White_Space characters and the full `u32` range retain
their original meanings. The output suffix and unused scratch suffix remain
unchanged. Every failure preserves both entire mutable spans.

Let `S` count parsed tokens below 10,000 and `L` count the remaining tokens,
including duplicates. The retained HIA implementation checks these capacities
only after the complete input has passed UTF-8 and integer admission:

| Span | Required bytes |
| --- | --- |
| Output | `8 + 4 * (min(S, 10000) + L)` |
| Scratch | `(1250 if S > 0 else 0) + 4 * L` |

Each mutable span may be 1 MiB for every accepted input. A large ID requires
at least five bytes and adjacent tokens need at least one whitespace byte, so
`L <= floor((input_bytes + 1) / 6)`. The Rust bridge uses this bound and the
analogous total-token bound to allocate smaller spans from input length alone.
It does not parse tokens to choose a capacity or retry the HIA operation.

| Status | Meaning |
| --- | --- |
| 0 | Complete ordered unique child list published |
| 1 | Whole-input UTF-8 error |
| 4 | Empty unsigned integer category |
| 5 | Invalid unsigned integer digit |
| 6 | Positive unsigned integer overflow |
| 100 | Input exceeds the original 1 MiB limit |
| 102 | Valid input with insufficient output capacity |
| 103 | Valid input and sufficient output with insufficient scratch capacity |

Error precedence is input limit, complete UTF-8, first integer error in input
order, output capacity, then scratch capacity. A later invalid UTF-8 sequence
therefore precedes an earlier integer error. A refused input never publishes
a partial list.

## Rust bridge

[binding.rs](binding.rs) invokes the actual static symbol exactly once and
copies its validated result to `Vec<u32>`. It checks the count against the
allocated span, checks strict numeric ordering and uniqueness, and rejects
changed output suffixes or outside-span canaries. A failed call must preserve
both complete buffers. Unknown or inconsistent statuses return the explicit
`InvalidNativeChildren` error.

Only UTF-8 refusal reconstructs a standard `Utf8Error` from the original bytes,
preserving `valid_up_to` and `error_len`. Integer refusals reconstruct the same
standard `ParseIntError` kind with fixed invalid `u32` literals. The success
path calls no Rust UTF-8, token, integer or set parser. Typed errors remain
available to the ordinary Worker's malformed-proc retry policy. Selection by
the ordinary Worker is a separate integration step.

## Source and archive provenance

[static_build.py](static_build.py) admits the exact existing HIA source and
three explicitly selected dependencies. It binds the retained `child_ids`
declaration and unchanged token-loop bytes, and captures the complete current
Worker source in the build receipt. Historical source guards remain intact.

The pinned selfhost compiler emits a real ELF object. `objcopy` changes the
sole public symbol name; independent ELF parsing checks that executable bytes
remain identical and rejects imports, relocations, additional allocated
storage and unexpected exports. The deterministic archive contains exactly
that object. A separate byte parser verifies the actual archive member and
symbol index independently of `ar` output. Source and tool changes during the
build prevent successful publication.

From the repository root with the locked clean Hepta checkout and native
compiler configured, use a canonical fresh output path (`/var/tmp` may resolve
to `/tmp` on the executor):

```sh
bash scripts/project-preflight.sh
python3 -B -m hia.platform.worker_proc_children_callable_v1.static_build \
  --output /tmp/new-proc-children-build
python3 -B -m unittest hia.tests.test_worker_proc_children_callable
```

The suite executes independent C and Rust clients against the real archive.
The exact pinned Rust compiler runs the unchanged original token loop and
compares values and standard error metadata over the retained complete corpus,
maximum 1 MiB cases, and actual live, unreaped and reaped child-file records.
Additional controls exercise refusal atomicity, capacity precedence, guard
pages, concurrent repeated calls, source changes, archive damage and deliberately
corrupt diagnostic frames from a separate test-only provider. The fixture
provider never enters the product archive.

These observations cover the callable single-file parser. Directory acquisition,
cross-file ownership, descendant supervision, ordinary Worker selection, other
targets and whole-chain release retain their own acceptance requirements.
