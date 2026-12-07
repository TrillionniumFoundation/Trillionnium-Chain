# Linked Release Finality V2 two-phase verification

One native call receives one independently admitted roster, one context and
statement pin pair, and both parsed certificate phases. It privately assembles
each original typed phase input from the same exact roster and pins, fixes
phase tags to availability then commit, and executes the existing strict
native verifier twice in that order. No host verdicts, prechecked signer
counts or signature results enter this call. Its private intermediate
results are not published between phases.

The input is RLF2P001, 64 context/statement pin bytes, 64-bit LE committee
and availability projection extents, exact RLFI0001 committee bytes, then
availability and commit parsed certificate projections. The terminal commit
projection consumes the remaining bytes. Scratch needs 140800 bytes;
its suffix is preserved. Output needs 24 bytes. Only after both phases pass,
success writes three u64 LE words: commit view, availability signer count,
commit signer count. Every refusal leaves all output unchanged; status 1
is local framing, 2 capacity, 4 allocation; other statuses originate in
the existing typed phase checker.

This is not a trust source or a complete raw-release owner. Caller must
establish the roster and input pin provenance, and obtain the projections
from the canonical parsers. No model quality, retention acceptance, or
production authority is inferred. The differential compares the retained
signed fixture and altered raw bundles with the original locked reader,
using actual native input producers and native linked phases.
