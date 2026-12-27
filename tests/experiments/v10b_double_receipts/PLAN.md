# Twice the observation horizon at a fixed receiver quota

Test whether the 1.15 s historical-reply worker result continues after
the first five handoffs. Run 80 at 1.15 s before and after the long series.
In between, run 160 at 1.15, 1.30 and 1.45 seconds and then reverse the order.
These are new services on the same host. Preserve all earlier timeouts.
The only external observer change is permitting final height 288, already
used by the development reserved-service control. No native limit changes.

Keep 120 of 128 and a 10 s lead. Demand 256 transfers per populated block
and ten populated blocks out of sixteen. Each change uses a SQLite backup,
one active writer and a complete walk back to the original live anchor.
Request both scheduled copies of every six-successor reply, with the original
producer clock. Read the actual byte lengths. The 25% CPU cap, 2 GiB,
no swap and 500 s wall limit apply to an entire service including its
threads and subprocesses. All are development fixtures.

Report first and second 80 live blocks separately, including the first
half's inherited backlog at the split and how long the queue takes to
drain. Preserve each 1 s production binding and each 6 s startup and
block deadline, and 250 ms and 1 s read targets. An 80-block success
cannot substitute for 160. No performance guarantee beyond the trace.
