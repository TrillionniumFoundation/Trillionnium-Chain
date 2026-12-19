# Private upgrade proposal budget value

The native kernel answers only the arithmetic question at the original
[proposal budget check](../../../formal/pon-nakamoto-v1/upgrade_policy.py):
does the already-proposed total plus this bonus fit the cap? The caller supplies
the values; they carry no authority. The private 32-byte input is `UPBUDG01`
followed by little-endian u64 words for prior total, bonus and cap. The validated
integer domain is 0 through 2^63−1. A prior total above its cap is an inconsistent
snapshot and refused, not an original independently reachable policy state.
The sum is intermediate u64 (at most 2^64−2); no wrap or signed narrowing is
used. The return codes are 0 (fits), 100 (frame), 106 (inconsistent or out of
domain) and 109 (over budget). No argument buffer is written.

The differential invokes 26 real signed proposals in the unchanged original,
after actual evaluation and canary stages. It verifies totals and recorded
events before comparing both native emitters. This does not implement or accept
the original proposal receipt, check parent authority, reserve a budget, issue
a proposal, advance a ledger or adopt a model.
