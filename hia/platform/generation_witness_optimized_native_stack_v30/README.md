# V30 optimized native Witness composition

V30 binds the reviewed V28 signing authority into a new thirteen-object Witness
image. The V24 owner and public matrix-cache lifetime, V25 typed transport and
terminal priority, and V26 direct Linux socket provider remain separate,
unchanged dependencies. The final link replaces only the cached authentication
object with `optimized-auth-private.o`. It retains the same 68 public symbols.

The authentication source is `hia/platform/pq_sign_optimized_v28/auth.hepta`,
SHA256 `01f68e2248d7323e7656000e3750ce631ef145f0f985864aaff4a95d0ddacb51`.
Admission requires all 127 functions, 1,408 blocks and 7,596 operations, with at
most 114 blocks per function. The compiler caps remain 128 functions, 1,536
blocks, 8,192 operations and 256 blocks per function. Its original-Core
derivation is rechecked before each native build.

## Fresh qualification contract

Both backends emit fresh objects and images. Every object has source/Core/wire
provenance, explicit private-symbol binding, and independent complete linked
machine-text/relocation readback. The new build and qualification schemas bind
the optimized authority explicitly; frozen V24 and V27 receipts are not
relabeled as V30 evidence.

The independent Rust observer is derived from the frozen V27 source with only
six metadata-label occurrences changed. A reversible byte derivation binds the
complete source. Message bytes, seeds, random algorithm, all ordinary cases,
all fourteen fixed error cases, syscall lifecycle and the original 250 ms
deadline stay unchanged. The real Node oracle is built from clean original
44741f8fbd3315f1a2abdc567d715149cbdac898 and eleven fresh locked/offline libraries.
Native observations run before the original processes.

The reader checks actual complete signatures, retained requests/replies,
native clock/syscall observations, transient and terminal state, followup
effects, authority history, CAS behavior and owner/descriptor release. Source
and reader rejection controls run without adding native calls. All timing
samples and failed attempts belong to their actual source interval.

## Invocation

With the pinned HIA compiler/toolchain and Rust 1.95 paths configured:

```sh
bash scripts/project-preflight.sh
python3 -B -m unittest hia.tests.test_generation_witness_optimized_native_stack_v30 -v
python3 -B -m hia.platform.generation_witness_optimized_native_stack_v30.qualify \
  --original-root /absolute/clean-original-447 \
  --output /absolute/fresh-v30-evidence
```

The public runner additionally requires an exact triggering-commit input
receipt and checks the complete independent readback and altered-receipt
rejections. All source files and raw observations are retained by the gate.

This bounded profile does not activate the default Node, retire the original
constructor, certify inherited deadline modes or all error domains, or qualify
the whole Chain. Persistent mutation adoption requires a separate new profile
and a fresh qualification. The existing V24, V27 and V29 modules remain frozen.
