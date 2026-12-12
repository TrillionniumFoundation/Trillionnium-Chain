# Complete resident member copy

The bounded CSC1 kernel reproduces the ordered payload and exact length of
one full resident model or environment file at the original sealed loader's
copy stage. It is not the one-held-cache-chunk reader. A private frame holds
CSC1, the declared little-endian u32 byte length (1–65,536), the u8 count
(1–128), their ordered little-endian u32 copy-block lengths, then the
concatenated immutable block bytes in that order. Every positive block must
fit the remaining declared length; the final total and complete input must
exactly match. No output is written until the whole frame and capacity pass.
Success copies only the exact declared bytes; status 10 means length/extent
mismatch, 102 means short output, and 256 means malformed private shape.
Scratch and output suffix stay unchanged.

The frozen Rust differential runs the original seal_declared_loader call
including actual memfd creation, copy, seals, and both original digest
checks. The temporary observer reads exactly those original sealed
descriptors positionally and compares with both pinned HIA images,
including multi-block files. In a separate exact original two-owner test,
both decisions are reopened before invoking the next original task; actual
model/environment bundles are sealed during each guarded callback under
the original SQLite writer fence. Parent/candidate bytes differ and an
unselected candidate cannot invoke the other callback.

Native consumes copies of the ordered source spans, not an original
descriptor or storage authority. It does not create, seal, verify, or
publish an FD, run a model, authorize a task, or establish independent
evaluation, NoUpdate or FinalUse. The original callback, resource/deadline
policy, pathname, readback and durable selection authority stay unchanged.
