# Release Finality V2 admitted raw extent

The qualified raw-capsule implementation admits a private framed input of up
to 1,048,576 bytes; the retained public Rust reader admits a separate lexical
input of up to 2,097,152 bytes for each original JSON document. Those limits
differ for rejected data. They do **not** imply the private framing can cut
off an otherwise valid original V2 certificate under the retained grammar.

Each accepted object has exactly its original keys. Its variable values
are bounded: at most 32 members and 32 votes per phase, unique fixed-width
64-character keys or digests, 128-character signatures, fixed profile and
phase strings, and nonnegative canonical integers below 2^63 (availability
view is zero). At 32 members, original strict quorum inequalities permit a
two-digit fault bound and quorum. Presence of the optional 64-character
next-committee digest produces the longest accepted statement. Canonical JSON
does not emit escape sequences for any of these accepted strings.

The upper bounds in the original grammar are 28,278 bytes for the bundle,
2,328 for the pinned committee and 409 for the pinned context. Including the
32-byte frame header gives 31,047 bytes total. The
[full-roster test](../../tests/test_release_finality_raw_capacity.py)
generates a genuinely signed accepted maximum-length witness through the
retained test signer, verifies these exact extents and compares both native
backends with the actual retained Rust public verifier. It separately tests
the minimum valid quorum for this committee and refuses insufficient,
duplicate and corrupted votes.

This does not establish identical errors or error ordering for arbitrary
invalid inputs, trusted provenance of private pins, or a production Node
switch. Future protocol schema changes must recompute the extent bound.
