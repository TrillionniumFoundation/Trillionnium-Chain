"""Join successful caller and server timing spans in a single process.

All inputs use integer nanoseconds. The server observer is created before the
caller epoch. Service records and calls are paired in their serial lane order.
"""


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def ordered(*stamps):
    require(all(type(t) is int and t >= 0 for t in stamps)
            and list(stamps) == sorted(stamps), 'ordered integer timestamps')


def clock_offset(lanes):
    """Feasible range of server ticks minus caller ticks at the same instant."""
    lo, hi = 0, None
    for calls in lanes:
        previous = 0
        for row in calls:
            a, b = row['call']
            ordered(previous, a, b)
            previous = b
            begin = row['accepted']
            end = row['encode'][1]
            ordered(begin, *row['decode'], *row['encode'])
            lo = max(lo, end-b)
            hi = min(hi, begin-a) if hi is not None else begin-a
    require(hi is not None and lo <= hi, 'common observer clock')
    return [lo, hi]


def visibility(submit, heads, history=()):
    """First observation of each generation or a successor on one append-only path.

    Each successful Submit holds the owner mutex from commit through the end
    of result collection. A Head takes that same mutex inside its dispatch gap.
    Time endpoints may coincide, using logical order for ties.
    """
    offset = clock_offset((submit, heads, history))
    previous = 0
    for item in submit:
        ordered(previous, item['commit'][0])
        previous = item['result'][1]
        ordered(item['decode'][1], *item['commit'], *item['result'], item['encode'][0])
    observations = []
    last = 0
    for row in heads:
        g = row['generation']
        require(type(g) is int and last <= g <= len(submit), 'monotone generation')
        last = g
        a, b = row['decode'][1], row['encode'][0]
        if g:
            a = max(a, submit[g-1]['result'][1])
        if g < len(submit):
            b = min(b, submit[g]['commit'][0])
        ordered(a, b)
        observations.append((g, a, b, row))
    joined = []
    k = 0
    for i, entry in enumerate(submit, 1):
        while k < len(observations) and observations[k][0] < i:
            k += 1
        if k == len(observations):
            joined.append(None)
            continue
        g, a, b, read = observations[k]
        c, d = entry['commit']
        x, y = entry['result']
        start, end = read['call']
        ordered(c, d, x, y, a, b, read['encode'][0], end + offset[0])
        joined.append(dict(
            first_generation=g, first_read_index=k,
            commit_end_to_activation=[x-d, y-d],
            activation_to_sample=[a-y, b-x],
            commit_end_to_sample=[a-d, b-d],
            result_end_to_sample=[a-y, b-y],
            activation_to_reply=[end+offset[0]-y, end+offset[1]-x],
            commit_end_to_reply=[end+value-d for value in offset],
            result_end_to_reply=[end+value-y for value in offset],
            reply_after_submit_return=end-entry['call'][1],
            request_to_reply=end-start,
            commit_phase=d-c, result_phase=y-x,
            sample_bracket=[a, b]))
    return dict(offset=offset, by_publication=joined)


def import_brackets(record, activates):
    """Local import epoch was created inside the caller's replay bracket."""
    a, b = record['call']
    u, v = record['local_import']
    c, d = record['commit']
    x, y = record['result']
    ordered(u, c, d, x, y, v)
    ordered(a, b-v)
    return dict(commit_end=[a+d, b-v+d],
                activation=[a+x, b-v+y] if activates else None,
                commit_end_to_activation=[x-d, y-d] if activates else None)
