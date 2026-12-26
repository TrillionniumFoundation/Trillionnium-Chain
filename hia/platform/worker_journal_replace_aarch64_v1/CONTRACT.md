# AArch64 snapshot replacement native foundation

This profile emits the complete snapshot-replacement owner as an AArch64 ELF
relocatable object through an explicit HIA constructor. The ordinary entry is
wjr_normal_start; the previously qualified Writer object's _start is retained
without renaming. The original C entry is trnm_worker_journal_replace_v1.

The six AAPCS64 arguments are path pointer/length, typed-input pointer/length,
the expected 32-byte digest, and an 80-byte result. The owner preserves the
original encode, snapshot-lock, same-read raw/view, digest comparison, atomic
write and first-error cleanup order. Encoder and digest are the unchanged
original HIA programs. Their explicit shared actual-slice entry keeps the
original Core, every other function, and every nonentry relocation. The
independently emitted bounded reference is retained; no compiler code is
changed.

The constructor request is WJRCARM1 followed by the exact 8192-byte Lock head
and complete 61440-byte Reader image. It copies those payloads into a fixed
74256-byte owner object, preserving every other ELF byte. The 20480-byte Lock
image and Reader share the exact same 12288-byte File implementation. Final
linking must supply the separately qualified Writer object and preserve the
layout assertions in layout-required.ld, including separate RX and RW
segments. That file is an assertion fragment, not a standalone linker script.

Assembly, object generation, native linking, constructor execution and complete
original behavior qualification are distinct evidence stages. An emitted object
alone does not establish native execution or full semantics. This foundation
does not select a Cargo profile, activate production, retire Rust, establish
whole-Worker completion, or establish a self-hosted ARM compiler.

The unchanged original ordinary protocol uses a four-word request header,
path and typed payload bytes, and 32 expected-digest bytes. Its response is
96 bytes. Existing input ceilings and protocol errors remain unchanged.
