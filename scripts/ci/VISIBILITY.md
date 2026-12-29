# Visibility of one actor's serial publications

`visibility.py` consumes positive normal-call spans in integer nanoseconds. It
reads no files and performs no I/O. Its output is a bound under the caller's
assumptions about event ordering. It gives no runtime or release authorization.

Use `visibility(submit, heads, history=())`. Each input is a list in serial
caller order, already matched one-to-one with accepted server records. Use
separate lanes for one publisher, one reader, and optional history queries.
The server observer starts before the caller epoch. Both epochs come from the
same process's monotonic clock. The server's `accepted` and completed `encode`
are inside the caller interval. All caller intervals share their own epoch.

- `call` holds [start, end] on the caller clock.
- `accepted` is a server timestamp after socket accept.
- `decode` and `encode` are server [start, end] spans for body decoding and
  response encoding.
- Each publisher additionally supplies the server `commit` and `result`
  spans. It holds the same exclusive owner through both. A successful
  publication happens during `result`.
- A head response includes integer `generation`. Assume one continuous owner,
  starting at generation 0, incrementing once per successful submission. A
  head reads that owner under the same mutex between decode and encode.
  A later generation counts as a successor only on the same append-only path.
- `offset` bounds server ticks minus caller ticks. Each element of
  `by_publication` gives the first observed generation at least as high as
  the publication. An absent read is null. First-read indices are zero-based.
  `sample_bracket` uses the server clock. Elapsed intervals use [min, max].
  `reply_after_submit_return` is a signed caller-clock difference.

A separate helper, `import_brackets(record, activates)`, takes an outer
`call` on the caller clock and three child-epoch intervals, `local_import`,
`commit`, and `result`. The child epoch must start inside the call. Only a
confirmed target-publication path should set `activates=True`. A stored
prefix has no activation timestamp by implication.

These bounds characterize observation times, not a proof of durable write
completion, future progress, continuous availability, or finality.
Run `python3 -ISBO test_visibility.py` with only the standard library.
