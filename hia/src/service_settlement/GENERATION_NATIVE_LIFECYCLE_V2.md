# M12 six-event native lifecycle candidate

This bounded one-call slice starts with empty state and replays one
record's ordered Prepare → Intent → BindJob → Verified → Settlement
→ Payment history. Three little-endian u32 lengths (BindJob, Verified,
Settlement) precede the unmodified 100-byte original Borsh configuration
and six unmodified original Borsh events. The final Payment event is
354 bytes. Scratch needs 1,264 disjoint bytes.

The exact previously qualified native prefix produces the prepared
record ID and last anchor. The join builds the suffix input from those
native outputs and the original immutable Prepare statement and funding
bytes. The suffix passes accepted state through each later reducer.
The caller does not supply later state, a preaccepted operation, or
any intermediate flags. Only complete success publishes the final
241 bytes: flags, anchor, record ID, settlement operation. Prefix
errors are unchanged; suffix errors have 4,000 added. Private frame,
capacity and allocation failures are 101, 102 and 103.

The exact retained Rust State::apply differential begins from empty
state and runs all six events in order. The first three events are
actual prior commits from locked original SQLite fixtures. The last
three are synthetic typed observations, not actual proof or payment
authority. Both pinned HIA backends build the linked 40-function
closure. The result qualifies only this single-record event order;
it does not persist state, interpret arbitrary histories, run a
proof, move funds, or establish a durable authorized owner.
