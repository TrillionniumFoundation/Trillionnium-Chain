# M12 ordered two-proposal replay gate (bounded, no SQLite effects)

This native leaf applies a complete supplied prefix, then exactly two proposals
in order to **one private** retained record/operation/anchor state, using the
unchanged `gpo_replay` and helpers from the existing owner. Proposal 2 sees the
effects of proposal 1: it does not replay against the old prefix or accept an
externally supplied projection. The leaf releases no candidate or map, on
success or refusal. Both machine-code backends are tested with exact Borsh bytes
extracted from two actual journals committed and cold reopened by the pinned
Rust owner. The reversed Intent/BindJob proposal pair is refused; the locked
Rust public BindJob operation independently refuses the first reversed proposal
at the exact prepared head.

Three-buffer leaf `f0(readbuf, mutbuf, mutbuf) -> u32`. The first buffer
contains `GPG2`, the original 100-byte configuration, a little-endian u32
prefix count, then exactly that many prefix Events and exactly two proposals.
Each Event has a little-endian u32 length and its unchanged Borsh payload.
Limits: 1–16,384 bytes per Event, 1–4,096 records, 4,096 operation keys,
at most 12×the configured record limit total Events including the two proposals,
and a 1 MiB whole frame. The second buffer is unchanged even on success; the
third must supply 1,328 scratch bytes; those bytes are not an output contract.
Return 0 means all Events were semantically accepted in this private replay, 101 is
framing/business refusal, 102 is capacity, and 104 is private allocation failure.

The prefix and both proposals are caller-supplied bytes. This is not evidence
that the prefix is a live or authenticated journal head, does not authorize an
append, and is not connected to the existing structural two-event owner. A
transactional batch owner still needs to feed a verified held snapshot through
this same reducer state, bind both exact proposals and their canonical roots
to the same two INSERTs and metadata CAS, independently semantically verify
transaction-local and postcommit readback, and preserve the commit uncertainty
boundary. This leaf implements none of those SQLite actions and does not change
the existing B29 or v4 interfaces, native compiler pin or resource limits.
