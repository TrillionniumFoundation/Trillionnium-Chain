# M09 Worker two-pipe collection round

`pipe_collection_round.hepta` is a private finite policy boundary for one
iteration of the retained bounded Worker collector. It runs stdout first,
reserves its successful reads against the one original budget, then runs
stderr only on stdout success. Each stream still has at most eight
observations of at most 8,192 bytes each. The parent receives no wait
decision until both stream drains succeed. EOF changes the corresponding
pipe state and counts as progress. Wait interruption takes precedence over
sleep and terminal decisions. An exit observation is insufficient to return
collection without EOF on both streams.

The 55-byte input holds stdout-open, stderr-open, wait observation
(0 running, 1 exited, 2 interrupted, 3 error), initial budget (LE u32,
at most 8 MiB), stdout's 24 bytes of read observations, and then stderr's
24 bytes. Each read observation is a kind (EOF 0, bytes 1, WouldBlock 2,
Interrupted 3, error 4) and byte count (LE u16, nonzero only for bytes).
Read observations not reached by the original collector are ignored.
A stdout error leaves stderr unvisited. Either drain error leaves the wait
observation unused.

The nine-byte output is a round action (0 continue without delay, 1 stdout
error, 2 stderr error, 3 wait error, 4 collected, 5 retry after interruption,
6 idle delay) and two LE u32 observations after stdout and stderr,
respectively. Each packs remaining shared budget in bits 0–23, drain
outcome (0 normal, 1 aggregate limit, 2 I/O error) in bits 24–25, progress
in bit 26 (zero because progress is unavailable on error), pipe-open in bit 27,
and attempted reads in bits 28–31. Unvisited stderr is `0xffffffff`.
Result 100 means bad extent or malformed consumed input, without changing
output or scratch. Result 0 commits only the nine-byte output prefix.

The differential compiles the exact retained `drain` and its exact
two-drain/wait/progress loop fragment. The surrounding fixture uses bounded
scripted observations and captures actual bytes/read outcomes from a
confined, self-spawned child’s two pipes (adequate, exact, and insufficient
shared budgets). Physical child reaping is only fixture setup; the wait
adapter records calls and supplies the fixture observation, and the delay
adapter records intent. Neither adapter is linked into HIA. The native
module does not own bytes, descriptors, PID identity, the original timeout,
sleeping, signaling, cleanup, or reaping. This does not transfer production
ownership or claim a native process supervisor.
