# M12 two-record indexed prefix route

This qualification kernel handles Prepare A, Prepare B, then two Intent
events in either record order and two BindJob events in either record order.
One native call uses no host key map, decoded ID, projected flags or route
decision. The input has two LE u32 BindJob byte lengths, then the six exact
Borsh events. Fixed Prepare and Intent extents are 866 and 249 bytes;
BindJob extents are 133–645 bytes. Scratch requires 1,264 disjoint bytes.

Each Prepare passes the native codec, deriving the original statement ID
and registering the exact statement/task pair in the native in-memory index.
Intent looks up its record and reserves the projected provider-operation key
in the same global operation index. BindJob selects its record, passes that
row's flags and provider fields into the exact native BindJob reducer, then
advances only the selected row. Operation collisions across records refuse.
Equal provider job strings under different legal record-scoped operations
are allowed, as in Rust. Only success emits 66 bytes: two flags/ID rows in
Prepare insertion order.

Qualification compares original State::apply for two cold-reopened fixture
prefixes and derived interleavings, collisions, incorrect bindings and
repeats. Both pinned HIA emitters match inside the measured envelope.
An initial direct smoke compile refused a duplicate SSA name; the corrected
source was tested. This route does not run the full Prepare or Intent
authority, anchor, clock, funding or expiry checks, qualify general event
order, persist state, or replace the production replay owner.
