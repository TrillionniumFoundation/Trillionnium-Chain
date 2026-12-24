# M12 two-record Verified / Settlement extension

One native call first executes the exact two-record semantic prefix, then
two Verified and two Settlement events. Either record may be selected
first within either pair. The input begins with four LE u32 tail-event
lengths, then the unchanged two-record semantic prefix and four exact
Borsh events. Each tail event is bounded to 16,384 bytes. Scratch must
provide 1,264 disjoint bytes.

The controller constructs two held record views from the accepted native
prefix and exact Prepare statement bytes. It carries the latest global
anchor and selects each later record by its exact ID, forwarding only its
own flags and statement into the original-shaped native reducers. The
first settlement checks both provider operation keys; the second checks
those keys and the first accepted settlement operation. It cannot use a
host-supplied operation census or an independently preaccepted later
record. Success alone emits 306 bytes: two Prepare-order flags/ID rows,
latest global anchor, and two Prepare-order settlement operation keys.

The independent locked Rust witness executes the verbatim retained
State::apply on the same ten events, beginning from empty state. The
prefix is based on real cold-reopened fixtures with a derived second
operation/ID. The Verified and Settlement test values are trusted
synthetic fixture data, not executed proofs or signed submissions.
The tests include reversible interleavings, cross-record operation
collisions with both provider keys and the first settlement, and
global anchor, original clock, expiry, and verdict binding refusals.

This is a measured finite semantic envelope: no Payment, arbitrary
tail ordering, live proof verification, durable SQLite ownership, budget
qualification or production activation is claimed.
