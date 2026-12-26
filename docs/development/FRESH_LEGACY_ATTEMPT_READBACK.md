# Fresh legacy attempt accounting readback

The existing donor's bounded child attempt recorder and retained cost reader
are placed in a separately invoked development-only module, not an execution
fallback for current funded requests. The latter need the exact owned
collector and policy of their own schema. Old V1/V2 readback remains historical,
with no completeness or isolation claim.

Run `python3 -B -m unittest discover -s scripts -p test_dev_attempt_cost_fresh.py`.
The controls execute a new local disposable Python child using actual
wait4, test actual nonzero exit and timeout/reap, then verify retained
hashes, counters, flags and epoch/family refusal. V2's separate shape
fixture deliberately asserts no execution authentication; it is not
a measured historic receipt. No original capture, business settlement,
payment or production path is imported.
