# Genuine HIA journal read handoff

Apply read-hia-composition.patch only after the first reader batch is committed.
handoff.json supplies the exact old/new SHA256 for twelve changed files and
the qualified source/evidence identity. The patch passed git apply --check
against the shared checkout; this handoff has not modified shared production.

The source remains frozen in ../read-hia-composition-source. Detached code is
in ../read-hia-composition-code-v1. Do not copy either source tree into a
repository qualification directory. This handoff folder contains only patch,
metadata and archive files; all actual source bytes are inside the archive.

Five fresh tests passed in126.791s (wrapper126.939s), with86 unchanged source
inputs,84 original/native cases,15 ordinary streams,C11/C++17 consumers and31
actual damaged-evidence refusals. The archive retains all original observations,
binaries, source captures, compiler calls, the failed literal constructor and
its reproduced exit2, the passing HIA-copy constructor, and runtime receipts.

The final53248-byte image has validator text at8192, unchanged file image
at40960, RX49152 and RW4096. Existing public read-entry offsets are unchanged.
Use contract-derived file entries and the same embedded file/cache instance.
HIA now performs UTF8/count/LF/byte semantics after bounded I/O. File/locking,
metadata, mapping and syscall behavior remains the explicit reviewed ISA boundary.

The HIA constructor copies an exact source-bound compiler output from its
private request; that constructor is not an authentication interface for
arbitrary code payloads. No compiler/profile limits changed and no runtime host
business implementation was introduced.

Complete archive: complete-evidence/read-hia-composition-complete-evidence.manifest.json.
Independent fresh-process archive readback: independent-archive-readback.json.
There are no excluded payloads. Read ownership completion is not full Worker,
Node, service-budget, production activation or original-package retirement.
