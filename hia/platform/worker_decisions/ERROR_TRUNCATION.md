# Ordinary Worker diagnostic truncation selection

The fifth entry in the existing opt-in `worker-decisions-candidate` Selfhost
profile is `adapter_error_truncate_v2`. Its unique raw static symbol is
`trnm_worker_adapter_error_truncate_hia_v2`; it uses the existing six pointer
and `usize` extent arguments with a `u32` return status. It implements the
actual `truncate_for_error` formatter. Both unchanged callers in
`run_llm_adapter_once` select it through that function, after the existing
stdout/stderr decode and trim operations.

The default profile calls `truncate_for_error_original`, whose only change is
the explicit declaration rename. The selected profile requires the native
result and has no Rust fallback. A malformed native response or allocation
failure is returned by the typed carrier and rejected by the selected caller.
The carrier validates the complete input frame, returned width, output UTF-8,
unused output bytes, and scratch preservation.

The request has one owned input copy and the output capacity is bounded by the
UTF-8 scalar limit and the largest decimal suffix. It has no policy input byte
ceiling. This adds framing allocation and a copy compared with the original
Rust formatter; no allocation count or performance equivalence is claimed.
The typed carrier operates on valid Rust strings, while the kernel separately
validates its complete wire UTF-8. NUL, combining marks, joiners, and astral
scalars keep the original scalar-count behavior.

## Preserved originals

The source guard retains these existing full declarations:

- `truncate_for_error`: `b9a609e877636ebe0738aaaa67a65d02f8acdc402c84b41ea2ab00ede415e258`
- `run_llm_adapter_once`: `302b266226c513141e0cf9df29da99e0a7075a5202416606b950bb34c607df6b`

The new diagnostic inverse accepts only the exact selected wrapper, retained
original and added test-module declaration. Removing them must recover the
entire previous retry main, SHA
`8e9804a49445841eb21018956eccf5a05ef6888126aaca609feb5005d3a864f0`.
The unchanged retry inverse then recovers the complete historical main, SHA
`479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d`.
No historical hash is repinned. The existing retry rejection tests retain all
eight mutations; their accepted error text also permits an earlier rejection
by the new complete-main inverse.

## Actual caller qualification

Three shared tests execute in both complete ordinary Worker profiles. They
compare 132 scalar/full-width/large-input formatter cases to the retained
original, and execute ten real private subprocess cases through
`run_llm_adapter_once`. Those subprocess cases cover nonzero exit stderr and
successful exit invalid stdout, including lossy UTF-8 replacement, trim, NUL,
and data above one MiB. The actual standard response parser supplies the error
in the stdout comparisons. No replacement formatter or parser is an oracle.

The full qualifier requires the three new comparisons in both test rosters,
preserves all six selected-only tests from the first four entries, verifies all
five native entry bodies in each selected ELF, and binds the complete original
main recovery evidence. Its normal full Worker, integration, strict Clippy and
format checks remain required. Production activation, whole-Worker retirement
and end-to-end performance claims remain outside this increment.
