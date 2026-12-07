# M12 two-record semantic Prepare → Intent → Bind prefix

This native one-call component preserves the global order of two Prepare
events, followed by two Intent events and two BindJob events. Either
record may be selected first in the Intent or BindJob pair. The wire is
the original 100-byte Borsh configuration followed by the earlier
two-record route frame: two LE u32 BindJob lengths, then all six exact
Borsh events. Scratch is at least 1,264 bytes.

The exact native Prepare reducer checks each event against the current
global anchor, immutable configuration, original clock/deadline and
funding rules, and prior record/task census. After each success the
same native call stages the accepted anchor and record data. The exact
native Intent reducer then selects each record by ID, checks that same
global anchor, the selected statement's original clock/deadline, the
intent/cancel/failure fence, and the previously reserved shared
operation. In particular, the second Intent cannot bypass a later
anchor just because its own Prepare anchor was older. No caller-supplied
intermediate anchor, clock outcome, record flags or operation census
is admitted. The existing native indexed route and BindJob reducer
finish the sequence. Only complete success publishes the two flags/ID
rows (66 bytes) in original Prepare insertion order.

The exact locked retained Rust State::apply witness checks genuine
original cold-reopened prefix bytes, a derived second operation/ID to
avoid the genuine fixture's shared-operation collision, interleavings
and synthetic negative controls. Both native emitters qualify this
finite global order only. No proof execution, external authority,
arbitrary event order, live owner or persistence is claimed.
An initial direct smoke compile refused one duplicate SSA name, which
was corrected before the tested final source.
