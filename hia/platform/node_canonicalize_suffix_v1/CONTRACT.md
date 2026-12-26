# Canonicalize suffix directory-check decision

This pure HIA leaf implements the suffix_requires_dir_check decision from
glibc 2.39 stdlib/canonicalize.c. It decides when the canonicalize resolver
must check a searchable directory after readlink fails. The resolver owns
the saved readlink errno and calls the separate effective-access leaf when
this decision is true. No filesystem operation is performed here.

## ABI

Selfhost Core-u32 C ABI, Linux x86-64:
trnm_node_canonicalize_suffix_hia_v1(input, input_len, output, output_len,
scratch, scratch_len) -> u32. The three pointers and lengths identify
live, nonoverlapping byte spans. Input includes exactly one final NUL and
no interior NUL. Empty suffix is represented by the one-byte NUL span.

Return 0 writes one output byte, 0 or 1. Remaining output and all scratch
bytes are preserved. UINT32_MAX rejects malformed input; UINT32_MAX-1
rejects zero output capacity. Input validation precedes output capacity,
and either refusal preserves every output and scratch byte.

The internal suffix_decide(i,start,end) function accepts an already
validated interval: start <= end < buffer.len(i), i[end] is NUL and
i[start..end] contains no NUL. It does not export a C ABI. The end index
is the excluded terminator position; decisions only read i[start..end].
This allows the resolver to borrow a span from its HIA state without a
Rust path parser. Its caller is responsible for these interval invariants.

The Rust bridge borrows a CStr, provides a one-byte output and an unused
zero-length scratch span, and checks the result and boundary sentinels.
It contains no alternate path decision.

## Semantics

Empty suffix and an ordinary leading component yield false. Repeated
slashes collapse for this decision. Trailing slash and trailing slash-dot
require a directory check. Slash-dot-dot requires a check when followed
by a slash or the terminator, even if further components follow it.
A slash-dot followed by a slash continues the scan. Encountering an
ordinary component returns false because canonicalize will check that
component later. Non-UTF-8 bytes retain their raw byte identity.

Examples: /./ordinary is false; /./../ordinary is true; /../ordinary is
true; /ordinary/.. is false. This is the pinned helper's lookahead rule.

## Validation scope

The test oracle compiles the exact helper body from the pinned glibc
source, preserving its copyright and license notice. Tests compare both
the HIA entry and the Rust bridge against that C object. Coverage includes
349525 short suffixes, all 255 non-NUL byte classes in seven contexts,
named paths, long suffixes, malformed spans, capacity and sentinel checks.

The compile fixture pins the existing toolchain and uses its selfhost
machine-code backend. It is isolated from production component manifests.
This leaf does not establish a full canonicalize implementation, a
qualified Node build, or a new published parent commit.
