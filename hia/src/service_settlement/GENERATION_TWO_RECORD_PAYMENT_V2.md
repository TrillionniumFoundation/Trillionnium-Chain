# M12 two-record Payment continuation

One native call executes the exact two-record Verified/Settlement controller
and then two 354-byte Borsh Payment observations. Either record may be paid
first. The extra observations follow the unchanged ten-event input. Caller
scratch is at least 1,264 bytes; the successful 306-byte result remains
two Prepare-order flag/ID rows, latest global anchor and two Prepare-order
settlement operations. Only complete success is published.

The controller takes accepted flags, IDs, anchor and settlement operation
from the earlier native result. Each original Payment reducer finds its
record and uses its own retained task, provider and funding obligation,
not an independently preaccepted caller projection. The second Payment
uses the first Payment's accepted global anchor and flags. A repeated
record, a mismatched operation, an unrelated subject, wrong task/provider,
or unequal gross and credit obligations cannot advance the candidate.

The locked reference executes the exact retained State::apply on all
twelve events from empty state. The initial prefix is based on genuine
cold-reopened SQLite journal bytes; proof, settlement and payment values
are synthetic typed fixtures. The measured finite order qualifies neither
external proof/payment authority nor general replay, durability or
production activation.
