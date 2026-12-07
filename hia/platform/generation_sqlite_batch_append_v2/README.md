# Atomic two-event checked SQLite append (M12)

One native continuation checks two existing bounded append-proposal frames
against their exact Borsh structure and event hashes before opening SQLite.
The two frames must carry the same journal, exact configuration and pathname,
consecutive signed SQLite sequences, and a matching intermediate root.
Inputs contain two little-endian u64 frame lengths followed by the two
complete existing private append-proposal frames.

After the native no-follow path preflight, one real write connection opens
a single BEGIN IMMEDIATE. It checks the original metadata, inserts the first
event and checks one physical changed row, then inserts the second event
on the same connection and checks one physical changed row again. There is
one old-head-to-final-head metadata CAS and one COMMIT. Intermediate phases
66–72 reuse the restricted physical INSERT continuation. Only final CLOSE
can publish the 40-byte new sequence/root.

Both pinned HIA emitters test two exact genuine Rust events against
a cold-reopened original durable prefix and the unchanged original cold
owner. An independent read-only SQLite connection sees exclusively the
old head after the first and second inserts and the uncommitted CAS.
Resets after either INSERT or CAS leave only the old head; a physical
post-COMMIT cut preserves the full new head and both exact rows. The
private carrier also records the actual SQL prepare and connection identity,
thereby checking a single transaction, not two adjacent commits.

This qualifies a two-event structural/hash-checked physical atomic write.
The genuine events were pre-admitted by the retained original owner; no
general in-transaction semantic replay, recovery authority, path-swap
resistance, production activation, or permission to retry is claimed.
