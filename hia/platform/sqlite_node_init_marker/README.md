# Original Node initialization marker prefix

A private Linux x86-64 HIA image reads from the original Node's held
initialization marker, passed as a duplicate on fd 0. It accepts no
arguments or paths, requires a single-linked regular file, and reads
at most 235 bytes using positional I/O. The image closes its duplicate
before reporting `IMK1`, the little-endian 32-bit count and that exact
prefix. It has no recovery or database operation. Positional reads leave
the original open description's offset unchanged.

The locked original Node still reads and independently decides whether
to recover. Its canonical 234-byte marker in each of the original legacy
and authenticated-state profiles is generated at the original init-intent
cut. Both HIA stock images observe the same held object without consuming
it. The unchanged original bounded reader agrees on empty, truncated,
different-context, oversized-prefix and exact files; the original refuses
the first four without creating SQLite, then recovers from canonical bytes.
The assembly is independently reconstructed, and only the HIA-emitted
images execute. This is a disposable qualification, not production routing
or a claim about other platforms or disk failures.
