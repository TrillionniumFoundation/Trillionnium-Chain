# Fixed native NOEXEC creation and frozen-original verification

This private Linux x86-64 fixture creates the exact existing 32,847-byte
member in a new anonymous file. The native child receives the previously
held sealed original member as fd 0 and the exact locked original test
executable as fd 2. No path, argument, scope, or descriptor number is
accepted from the payload. It requires the original 0400 mode, required
five seals and exact extent. It checks source EOF and copies at most
4096 bytes at once with positional read and write, then applies original
0400 and all five seals to the new NOEXEC memfd. It returns no payload.

Both pinned stocks emit the same fixed static 1024-byte ELF. The child
emits a 40-byte kernel-derived new identity and seal observation, duplicates
the same open file description to fd 0 and executes only the supplied
fixed original test entry through its inherited executable FD, with an
empty environment. Newly created fd 3 and executable fd 2 are CLOEXEC.
A late error may leave the diagnostic observation on stdout; the test
never accepts a prefix without successful original verifier execution.

The temporary frozen original receiver uses its actual unchanged
verify_sealed_member function on the inherited descriptor, never reopening
the file. It checks the native identity, extent, mode and all seals,
including EXEC; original accepted SHA-512 observation matches the
previously held member. The source remains unchanged, recipient
credentials match the original process and no socket or production
ownership/capability change is used. Both stock cases and all prior
checks use the one existing locked Rust build. The helper is uninstalled,
not a general command or production verifier.

After original verification, the same inherited open description is
borrowed by the existing bounded on-demand reader. Both byte-pinned
stock reader images are built before the one frozen Rust compilation
and that exact test binary binds their private fixture paths. The actual
unchanged original tensor parser reads from the newly created descriptor,
not from a full file buffer, re-opened path or refetched input. The four
creator/reader stock crossings cover the complete accepted original
readback and the original incompatible-shape refusal after the same
75 header bytes. Each runs the original 12 accepted and two refused
bounded requests; successful parsing exercises real kernel EOF. The
older original borrowed reader on the source provides the independent
accepted/rejected reference, and the new descriptor's identity, seals,
kernel offset and real/effective process credentials remain unchanged.

The original test for pre-seal copied-byte corruption also runs unchanged
in the one original locked build, checking digest refusal, no partial
published bundle and closure of its unpublished descriptors. Each stock
creator receives a private fixture copy with that same one changed byte
and unchanged extent, mode and seals. The unchanged original verifier
rejects the same new open description passed from the native creator
with its complete-payload digest error. No verifier-success or parser
marker may follow; the subprocess is reaped and no new descriptor is
returned to the parent. A wrong extent, wrong mode or a missing required
seal is rejected by the unchanged native creator before any result is
emitted. These controls change no original descriptor and are not a
production failure-injection or runtime option.
