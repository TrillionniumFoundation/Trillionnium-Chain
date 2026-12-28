# Read paired history clocks offline

Use these Python 3.10+ standard-library tools on local, trusted observations. Each
program prints a single JSON document. The two synthetic inputs contain no real
packets or measurements. Neither tool opens a service, changes a deadline, or
assigns confirmation, finality or execution authority.

Run from this directory.

```sh
python3 -ISB paired_clocks.py example_clocks.json
python3 -ISB paired_transfer.py example_transfer.json
python3 -ISB -m unittest discover -s . -p 'test_paired*.py'
```

## Work time in two windows

`paired_clocks.py` reads JSON or gzip-compressed JSON. Give it an original
two-window report, the smaller shape shown in `example_clocks.json`, or a
`cases` object mapping labels to either shape. All elapsed times use integer
nanoseconds. Each window must be 4,000,000,000 ns long. Only include observations
of the same ordered single-packet history in both windows. Establish that
identity before using the smaller shape, which preserves heights and cursors
but omits the packets.

For the report shape, each entry of `phases` supplies `honest_history` and
`independent_history_page_replay`. The program matches each accepted reply to
the corresponding entry of `signed_honest_packets` and the replay cursors.
It takes the completed work interval from
`native_import_observation.packets[0].phases`. The smaller shape pairs
`events[i].replays[j]` with `read_observations[i][j]`. Its work tuple contains
start, end, calling-thread CPU elapsed, completed and accepted, in that order.
Use JSON null for unknown thread CPU.

The first unaccepted replay or return at or beyond the deadline ends the
prefix. Deltas sum the second prefix minus the first up to the smaller
accepted count. The example matches one page. Its changes are 50 ns wall,
10 ns calling-thread CPU and 40 ns residual. A missing CPU measurement
keeps the CPU and residual deltas null. An empty match gives null deltas.
A signed residual can include scheduling, waits and work by other threads.
A complete Host checkpoint bucket, when present, records nested calls.
Its summed call wall time may overlap across threads. Keep it separate from
the elapsed interval.

## A client and server on one monotonic clock

`paired_transfer.py` reads a JSON array like `example_transfer.json`. Each
object describes one already paired request, identified by `id`. The caller
must establish a common monotonic clock domain and sample origin. Equal
origin numbers alone cannot establish that two clocks are synchronized.

- `client_origin` and `server_origin` identify the same origin in nanoseconds.
  `deadline` is the original effective cutoff relative to that origin.
- Each point contains a monotonic reading relative to the origin, cumulative
  process CPU, cumulative calling-thread CPU and a second monotonic reading,
  in that order. All readings are nonnegative integer nanoseconds. Use one
  process and one calling thread per side throughout a record.
- Client points are begin, ready to send, read finished or stopped, and
  check finished. When the client stops waiting without a reply, repeat
  the stop point for the final point if no further client work is measured.
- Server points are dispatch after receipt and ready to send the reply.
  Both are required even when the reply finishes late. Set `complete_reply`
  to true only when the client received the complete reply.

The second monotonic reading at each point defines the partition. Each
handoff includes communication and scheduling between markers. The five
durations in the example, in event order, are 9, 8, 56, 11 and 14 ns. They
sum to 98 ns. All durations in `within_request` stop at the earlier of the
client endpoint and the deadline. CPU fields describe the entire marked
interval on one side. They can overlap the other side's wall time. The
residual bracket covers only the ordering of the clock reads. It does not
calibrate clock accuracy, bound another host or isolate a particular cause
of delay.
