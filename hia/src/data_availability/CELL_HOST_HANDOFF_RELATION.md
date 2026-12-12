# Actual original CHB1/CPV4 host relation

The private HIA entry receives a phase byte, u16 big-endian wire length,
the original canonical CHB1 bytes, and only the inputs from the currently
reached original phase. Return statuses are 0 (match), 1 (mismatch),
and 2 (malformed private framing). It never writes output or scratch.

1. Compare the descriptor's TCV2 content pin to the actual authenticated
   content and supplied current content; compare the exact TCV1 version,
   both closure IDs and separate original model/environment generations.
2. Compare the shared worker/model family and four identity hashes,
   and require model runtime equal to the environment closure. The worker
   runtime is deliberately not compared to that closure.
3. Compare the actual held environment worker member's declared SHA-256
   to the independent CHB1 worker runtime.
4. Compare the actual held environment snapshot member's declared SHA-256
   to the independent CHB1 runtime snapshot pin.

The original CHB1 canonical codec, descriptor pin, both live CPV4
content_at checks, actual complete TCV2 model/environment scope and role
lookups, held file authority, deadline checks and original caller remain
unchanged. The native phase driver is private to the existing locked
test build with exact reversibility and no fallback once activated. The
same real original Linux signed CPV4 and sealed bundle test runs first
without delegation, then both pinned stock phases preserve the exact
error order and unchanged borrowed scope behavior. No SCM_RIGHTS,
routing, installation, current owner or FinalUse change is involved.
