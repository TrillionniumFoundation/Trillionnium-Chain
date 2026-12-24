# Original Node initialization marker file synchronization

This private Linux x86-64 HIA image receives the exact 234 marker bytes
through the fixture's anonymous stdin pipe, and the original exclusive
write-only open description through fd 1. It neither opens nor names
any file. It requires a single-linked regular 0600 file that is empty,
not open for append, and at offset zero. It refuses an input shorter
or longer than 234 bytes before writing. It writes the full frame,
executes actual file `fsync`, checks shared offset 234, and closes the
child duplicate before successful exit. No bytes are sent to a second
output. A failed write or sync does not fall back or claim rollback.

The original, independently run locked Node supplies the canonical bytes,
the exclusive file open, unchanged directory synchronization, and cold
recovery. The test-only substitution checks the live original description,
original-versus-native bytes, actual database recovery and cleanup, in
both legacy and authenticated storage profiles. Both HIA stocks reproduce
one fixed independently reconstructed image and pass short, long, empty
and already-written ordinary controls. This does not certify power loss,
production routing or portable ownership.
