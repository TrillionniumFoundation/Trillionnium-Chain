# Typed Release Finality V2 committee public-key admission

The kernel uses the existing native strict Ed25519 decoder and weak-point
check on every roster key, and requires unique strictly increasing keys.
It implements the point and ordering portion of the retained Rust committee
path. It neither parses original hexadecimal JSON nor authenticates roster
provenance, checks quorum, hashes a committee, or grants production authority.

Input is a concatenation of 1–32 decoded 32-byte keys. A partial key returns
local status 1; empty or oversized complete rosters, noncanonical or weak
points, and duplicate or descending keys return Committee (17). Scratch must
hold 140,800 bytes or status 2 is returned. Status 0 means the roster passes.
Output is untouched, as are input and the scratch suffix. Cryptographic work
may modify the scratch prefix on success or refusal.

The differential runs the original locked Rust verifier through committee
admission for genuine generated keys, the retained roster, weak and
noncanonical points, and bounded arbitrary point encodings, then compares
both pinned native backends and local buffer controls.
