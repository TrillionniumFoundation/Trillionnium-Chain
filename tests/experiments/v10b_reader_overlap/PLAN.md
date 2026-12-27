# Protocol for rolling readers on local stores

Use the pinned parent-walk observer and its producer reuse optimization in both
arms. Compare closing the only receiver before reopening (serial) with retaining
it through qualification of a second receiver on a fresh SQLite backup (copy).
Never admit another packet during a handoff. Require the candidate to open the
authenticated store, read the correct active state, walk to the base, recover
the exact completed set and reproduce each of seven group responses. Then
re-read the old active state and a completed response from the old handle
before dropping it. Any mismatch fails the trial. Keep the earlier stores
until the isolated test finishes. There is only one stream of admitted packets.

Two pilots then eight consecutive runs, serial/copy/copy/serial then
copy/serial/serial/copy. As in parent replay, use 25% of a CPU, 2 GiB and zero
swap, tmpfs, retain 120/128, issue 80 at a one-second interval and replace at
135, 151, 167, 183 and 199. Charge subprocess work, verify every archived view,
check the one-second binding and six-second scheduled startup/delivery limits.
Report total copied database bytes and peak memory. For admissible production
timelines only, examine actual intervals with a qualified native handle at
release deadlines, and test finite participation with successive reader IDs.
A nonempty interval alone proves neither live response service nor authority,
independent operation, throughput at scale, crash safety or economic finality.
