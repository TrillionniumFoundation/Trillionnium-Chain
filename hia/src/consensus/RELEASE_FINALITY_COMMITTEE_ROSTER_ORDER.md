# Native ordered Release Finality V2 committee roster

The `RLFL0001` envelope contains the original bundle, trusted committee,
and trusted context bytes. In one native call this component composes the
[three original loads](RELEASE_FINALITY_LOAD_ORDER.md) and the
[exact committee header phase](RELEASE_FINALITY_COMMITTEE_HEADER_ORDER.md),
then performs the remaining committee checks in the original order.

The `members` field must be an array with between one and 32 elements.
The native JSON walker records the element spans and establishes the count
before checking any digest. This is structural traversal of an already
canonically loaded value. It does not validate all digests before checking
keys. For each exact value span, the native entry:

1. Decodes the 64-digit lowercase digest; an invalid value returns Digest=26.
2. Decompresses the actual Ed25519 key and excludes weak keys; failure is
   Committee=17.
3. Requires strictly increasing original canonical signer text against the
   previous member. Failure is Committee=17.

An earlier invalid or out-of-order key therefore takes precedence over a
later invalid digest. An overlong roster takes precedence over either.
Only after all admitted members does the entry enforce the original policy:
`n > 3f`, `2q > n + f`, and `q <= n - f`. Because `n <= 32`, fault bound
above ten cannot possibly satisfy the first inequality and is rejected
before multiplication. After the first inequality, subtraction is defined;
doubling the already checked u63 quorum fits within u64.

The entry takes `f0(readbuf, mutbuf, mutbuf) -> u32`. The first 64 output
bytes are published only after every committee check: the 56-byte original
header result followed by member count (u64 LE). It requires at least
17,088 scratch bytes and uses internal disjoint cryptographic workspace.
Failure leaves all output unchanged; success preserves its suffix. Scratch
beyond the advertised extent is not touched. Local statuses 1–5 remain
separate from the original error classes, including load precedence before
any header or roster check.

The paired original differential invokes the unchanged Rust public entry
on the same raw spans, and uses the original Rust helpers to observe exact
successful committee bytes. Cases cover full 32-member keys, mixed original
rejects, maximum integer bounds, malformed canonical types, weak/invalid
compressed points, strict signer order, count masking, and quorum boundaries.
Wide cases use the existing private Selfhost input extent; Direct retains
the unchanged 1 MiB limit.

```bash
python -m unittest hia.tests.test_release_finality_committee_roster_order -v
```

This establishes the committee prefix only. A caller-supplied committee is
not independently trusted; this is not a public certificate verdict.
Trusted context shape, committee identity, context field binding,
statement/certificates, and shipped Node authority remain separate.
