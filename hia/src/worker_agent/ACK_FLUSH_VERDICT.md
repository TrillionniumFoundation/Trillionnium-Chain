# Bounded Worker flush verdict

The six input bytes are Boolean flags in the exact original classifier order:
commit usable, reveal usable, commit receipt observed, reveal receipt observed,
commit terminal, reveal terminal. Commit/reveal must both be usable before
evidence decides between accepted (0) and missing evidence (1). Otherwise an
unusable terminal commit takes precedence (2), then any terminal phase (3),
then transient/exhausted (4). Successful calls write the tag followed by four
zero bytes. Refusal changes no buffer. The operation performs no I/O.

The existing private frozen Rust qualification has an independent original
classification mode and a live native decision mode on both pinned stocks.
Both read original files and consume fixed typed adapter outcomes only. The
first original receipt-evidence lookup still precedes classification, and the
second original lookup before publication remains independent. Still-owned
Rust branches use the returned tag for the same status, reason and formatted
detail, and perform the existing ACK, Event and Progress appends. Classification
does not invoke the prior publication overlay, which is tested separately.
The production owner, ingress behavior, and real adapter dispatch are unchanged.
