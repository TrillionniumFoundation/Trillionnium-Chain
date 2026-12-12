# Exact raw finality shadow in an actual retained Node executable

This is a **test-only** Rust adapter, not a Node startup hook. It links the
locked, default-feature retained `trnm_pon_node` library and the privately
bound B60 HIA verifier object into one disposable executable. The builder
checks the native object surface and reads back its entire machine text
and resolved foreign calls in the final executable before any invocation.
Direct and Selfhost are built, linked and exercised separately.

The adapter reads the three original files once and uses the same bytes
for both calls: bundle, separately selected trusted committee and separately
selected expected context. First it calls the unchanged Rust
`release_finality::verify_certificate`. Then it forwards the raw bytes in
the `RLFL0001` frame to the native entry. It compares the complete native
64-bit status with the original error class or zero, and the exact 402-byte
projection when the original succeeds. Output and scratch suffix guards
must remain unchanged, and native semantic refusal must not write facts.
The 1 MiB Direct extent limit remains intact: its high-word ABI refusal is
not a comparable Rust semantic result. Selfhost covers the original
2 MiB per-document size boundary without changing either backend.

A fourth fixture file is the **receiver's independent test policy**. It is
read before the bundle: byte `00` alone means no next committee expected;
`01` plus 32 bytes pins a particular expected next-committee identity.
The pin comparison uses **only the original Rust typed result**. It cannot
be passed to the native verifier, inferred from the bundle, or satisfied
with data returned by the shadow. The test invokes the identical
original-signed transition under matching, conflicting and absent receiver
pins, and tests the original nontransition fixture under both policy choices.
The comparison emits no facts when the original fails, the pin disagrees,
or shadow parity fails. Match/difference bits are qualification diagnostics,
not authority. Any emitted 402-byte record is the original Rust projection.

```bash
python3 -B -m unittest hia.tests.test_release_finality_raw_shadow -v
```

The file adapter is not a retained path API, which does not exist. Inputs are
test-supplied regular local files, bounded to the original byte limit plus one
for oversize controls; this helper is not a durable file admission protocol.
An independent policy value in a fixture does not establish who is authorized
to supply it, bind it to canonical finalized state, or recover that binding
after restart. The retained tree provides no live finality consumer or
production trusted pin resolver. This test changes neither and does not
authorize activation, model approval, retention, or a committee transition.
