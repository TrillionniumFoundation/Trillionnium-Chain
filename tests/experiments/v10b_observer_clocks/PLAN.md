# Local clock comparison for real admission, activation, queries and reopen

The observer in reader overlap used physical time for planned starts, and
an explicit development timestamp advancing ten seconds per block. Record
wall time bracketed by the same monotonic clock already used in its native
stream. Capture at the beginning of receiver replay, around producer and
receiver live admission and activation calls, each scheduled live answer,
each receiver reopen at handoff, the last probe from the old handle, final
reopens and recheck. Keep relative wall times only. Timestamp arguments to
native APIs are unchanged. Reopen markers describe the call boundary only.

Run 16 live blocks on 16 historical at 1.15 s then 10 s spacing, 80 live
on 128 historical at 1.15 s, the first two in reverse order, and 80 on
128 at 1 s. The 10 s run is matched to the development time spacing.
Retain 9 or 120 blocks, 256 transfers per loaded block, a 10 s physical
lead and a SQLite copy every 16 blocks starting at the seventh. Use the
same 500 s wall cap per service, 25% CPU, 2 GiB and no swap.

Examine coherence of observed wall versus monotonic offsets and the
smallest additive residual for projected model ticks, with unit slope
and with the declared acceleration. Check native timestamp eligibility
of the known monotonically increasing development prefix under the
declared schedule, then compare to reinterpreting a real elapsed second as
one development second from the prefix origin. No wall epoch, time server,
inter-machine skew bound, cryptographic assumptions or deployment claim.
