# Active queries through a reader change

Loading a second reader does not by itself establish that a due request
can reach either one. Compare three receivers with the same producer reuse,
authenticated store, seven-group checkpoint and parent walk.

* serial closes the previous handle before opening the next one.
* copy keeps it while verifying its successor on a private SQLite backup.
* serve performs the same copy while a retiring reader services due requests
  against its stable, checked tip until the replacement finishes verification.
  In both copy arms verify another full response from the retiring reader
  before releasing it. Use one admission stream and one serial request queue.

Use each arm on a short pilot. Then use three cyclic orders of all three
arms so that each occurs once per position. Keep a 25% CPU cap shared across
all threads and subprocesses, 2 GiB and no swap. Retain 120/128 blocks, schedule
80 more at a one-second interval after a 10 s lead, with 256 transfers on the
first ten per sixteen. Five handoffs at 135, 151, 167, 183 and 199.

For each populated live batch create two repeat queries anchored at producer
readiness of its sixth successor plus 6 or 8 seconds. These are service
requests for a group already confirmed in the streaming path. Count all 100
per full trial. Preserve the scheduled time even if receiver activation
finishes later. Each service verifies all 256 transaction IDs and the active
view using native confirmations, then records start and finish. Keep the
reader live until the last request finishes. Recheck both original stores
and all replies after the run. No second clock or physical network.

Report actual response delay from planned request time, nearest rank p95,
worst case and counts within 250 ms and 1 s. Also check unchanged 6 s startup
and block delivery, 1 s producer binding, memory cost and original participation
using the observed tail. A reply is counted as a read, not a second transaction.
No improvement or production qualification is assumed.
