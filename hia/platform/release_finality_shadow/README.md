# Release Finality V2 private linked qualification

One ELF entry, `trnm_release_finality_shadow_v1`, owns the entire synchronous
prepared-capsule lifetime. It copies one existing `RLFR0001` frame (three
separate raw slices: the presented bundle, receiver-selected committee bytes,
receiver-selected context bytes). The bridge does only buffer checks, bounded
storage, calls to the two bound private HIA images, length handoff, and a
402-byte copy on success. There is no caller-supplied phase verdict or prepared
capsule. The first HIA image constructs the capsule; the second recomputes its
identity binding and validates both original certificate phases before writing
facts. The destination suffix is untouched, and any refusal produces no bytes.
This is a mechanical C platform adapter, not a pure HIA owner.

The two backends produce separate qualification artifacts. Their object
symbols, renamed text bytes and final dynamic exports/imports are checked.
A disposable child outside the compiler process invokes the exact inspected
linked image. The original observation comes from the locked Node library.
No result is an independently trusted pin, model approval, activation check,
or token usable by another API. This adapter is not wired to Node or to any
transport, mempool, release administrator or state mutation.

The retained read-only `trnm_pon_node::release_finality::verify_certificate`
is public, but has no live Node consumer in this checkout. Its eleven typed
`VerificationError` variants and Rust check order are part of the observed API.
The native private status codes do not preserve their identities or precedence,
and the native linked input cap is aggregate 1 MiB rather than Rust's independent
2 MiB per slice. The linked qualification is accepted-facts and scoped refusal
agreement, not an API replacement or proof of complete error/corpus parity.
A future integration would also need receiver-owned independent pin selection
and qualified artifact loading in the actual caller.

Run `python3 -B -m unittest hia.tests.test_release_finality_linked_shadow -v`
with the pinned HIA and locked Rust toolchain prerequisites.

## Checked C runtime profile

The C adapter explicitly retains `_FORTIFY_SOURCE=3` and stack protection.
Ubuntu GCC can import `__memcpy_chk` for its checked copy and
`__stack_chk_fail` for compiler guard failure. These are bounded-memory or
fatal libc effects; they do not introduce file, process, network or loader
authority. The C object and linked-image import checks admit exactly those
two additional names. The genuine HIA object import checks remain unchanged.

[The scoped ELF profile](c_platform_elf_profile.py) is copied from the fixed
Hepta compiler's ELF checker, with all parsing, bounds, loader-tag, segment,
export and rejection checks preserved. An exact source-AST comparison permits
only the documented module text and those two import additions; another
actual libc import remains refused. The pinned compiler and its original
owned-byte profile are not changed. Three controls also build a real
fortified shared object and execute 33 ordinary checked copies in a separate
C client. These controls establish the narrow C ABI profile, not full
finality, memory safety, or pure HIA ownership.
