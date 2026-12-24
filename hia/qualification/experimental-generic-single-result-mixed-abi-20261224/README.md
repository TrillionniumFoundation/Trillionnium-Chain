# Separate experimental generic single-result scalar/borrowed ABI

This is inert, opt-in experimental toolchain source and finite evidence, not
the current pinned compiler. The source under `source/` is reviewed only
against the exact upstream Hepta base and existing experimental borrowed
probe identities in the observation. Do not replace the stock compiler,
modify the existing byte-only admission, or load this into a deployed owner.

The new separately named mixed profile verifies the full implicit Core v8
module, requires an explicit immutable exact scalar roster of at most 127
single-result scalar functions plus one exact first three-loan `f0`, and
refuses explicit exports, nominal contracts, multi-result scalar exports,
unverified Core, allocating or private owner/task types, unsupported targets
and altered IR. It calls the unchanged existing scalar wrapper and unchanged
reviewed borrowed wrapper, then regenerates and checks complete ELF inventory
before publishing a relocatable object; the old byte-only API still refuses
the exact mixed source on both targets.

An independent generic Rust numerical and byte oracle on x86-64 and QEMU
AArch64, the separately compiled mixed profile on both those execution paths,
and unchanged stock Direct x86-64 produced identical 1,071,048-byte streams.
The corpus includes 512 unsigned-byte/Boolean scalar values, 917,504 signed
scalar comparisons, 512 valid borrowed calls, five ordinary semantic
refusals and fifteen native boundary controls per backend, including
numeric extent, null, address-wrap and overlapping-span refusal with
unchanged buffers. All 47 strict generation/admission controls passed.
Pointer provenance, physical ARM hardware, production activation, the
actual RequestStatus or optimizer modules, and whole-chain qualification
are not implied. The multi-result optimizer contract remains HOLD.

For independent review, copy only the new experimental module into a fresh
isolated copy of the exact previously reviewed Hepta+borrowed-probe source
and run the standalone `test_mixed_probe.py` with a fresh output directory
containing the exact generic fixture and the verified Clang executable.
The archive retains exact tested inputs, source, IR, objects, receipts and
raw generic streams; linked executables are hash-only.
